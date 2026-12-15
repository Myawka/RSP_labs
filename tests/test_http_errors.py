"""Тесты на уровне HTTP: поднимается только веб-слой (маршруты, обработчик ошибок,
промежуточное ПО). Сервис заменён заглушкой, БД не нужна."""
import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from internal.controller.dependencies import get_quiz_service
from internal.controller.setup import configure_web
from internal.domain import NotFoundError, ConflictError, InvalidInputError, ROLE_AUTHOR
from internal.security.tokens import TokenService

TOKENS = TokenService("http-test-secret-0123456789abcdef-0123456789", 3600)
# все маршруты теперь защищены: запросы идут с токеном автора (роль, которой доступно всё)
HEADERS = {"Authorization": f"Bearer {TOKENS.issue(1, ROLE_AUTHOR)[0]}"}
VALID_BODY = {"title": "Python", "time_limit_seconds": 600, "questions_count": 5}


class StubQuizService:
    """Заглушка: если задана ошибка, любой метод её выбрасывает."""

    def __init__(self, error: Exception | None = None):
        self._error = error

    def _maybe_raise(self):
        if self._error is not None:
            raise self._error

    async def create(self, *args, **kwargs):
        self._maybe_raise()

    async def get(self, *args, **kwargs):
        self._maybe_raise()

    async def list(self, *args, **kwargs):
        self._maybe_raise()
        return []

    async def update(self, *args, **kwargs):
        self._maybe_raise()

    async def delete(self, *args, **kwargs):
        self._maybe_raise()


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    configure_web(app)
    app.state.token_service = TOKENS
    # raise_server_exceptions=False: 500 приходит как обычный ответ, а не исключение в тесте
    return TestClient(app, raise_server_exceptions=False)


def stub_service(client: TestClient, error: Exception | None = None) -> None:
    client.app.dependency_overrides[get_quiz_service] = lambda: StubQuizService(error)


# --- ошибка валидации: все ошибочные поля в details, requestId совпадает с заголовком
def test_validation_error_lists_all_invalid_fields(client):
    stub_service(client)
    r = client.post("/api/v1/tests", headers=HEADERS,
                    json={"title": "", "time_limit_seconds": -5, "questions_count": 0})

    assert r.status_code == 400
    error = r.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert {d["field"] for d in error["details"]} == {
        "title", "time_limit_seconds", "questions_count"}
    assert error["requestId"] == r.headers["X-Request-ID"]
    assert error["timestamp"].endswith("Z")


# --- связь двух полей
def test_cross_field_rule_is_rejected(client):
    stub_service(client)
    r = client.post("/api/v1/tests", headers=HEADERS,
                    json={"title": "Python", "time_limit_seconds": 10, "questions_count": 5})

    assert r.status_code == 400
    error = r.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert error["details"][0]["field"] == "time_limit_seconds"


# --- неизвестное поле и неверный JSON -> MALFORMED_JSON
def test_unknown_field_is_malformed_json(client):
    stub_service(client)
    r = client.post("/api/v1/tests", headers=HEADERS, json={**VALID_BODY, "role": "admin"})

    assert r.status_code == 400
    error = r.json()["error"]
    assert error["code"] == "MALFORMED_JSON"
    assert error["details"] == [{"field": "role", "issue": "unknown field"}]


def test_broken_json_is_malformed_json(client):
    stub_service(client)
    r = client.post("/api/v1/tests", content='{"title":',
                    headers={**HEADERS, "Content-Type": "application/json"})

    assert r.status_code == 400
    assert r.json()["error"]["code"] == "MALFORMED_JSON"


# --- параметры запроса и пути
def test_limit_out_of_range(client):
    stub_service(client)
    r = client.get("/api/v1/tests?limit=1000", headers=HEADERS)

    assert r.status_code == 400
    error = r.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert error["details"][0]["field"] == "limit"


def test_path_id_must_be_a_number(client):
    stub_service(client)
    r = client.get("/api/v1/tests/abc", headers=HEADERS)

    assert r.status_code == 400
    error = r.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert error["details"][0]["field"] == "test_id"


def test_missing_token_uses_unified_error_format(client):
    stub_service(client)
    r = client.post("/api/v1/tests", json=VALID_BODY)

    assert r.status_code == 401
    error = r.json()["error"]
    assert error["code"] == "UNAUTHORIZED"
    assert error["requestId"] == r.headers["X-Request-ID"]


# --- ошибки предметной области из сервиса
def test_not_found_from_service(client):
    stub_service(client, NotFoundError("quiz not found"))
    r = client.get("/api/v1/tests/5", headers=HEADERS)

    assert r.status_code == 404
    error = r.json()["error"]
    assert error["code"] == "NOT_FOUND"
    assert error["message"] == "quiz not found"


def test_conflict_and_invalid_input_from_service(client):
    stub_service(client, ConflictError("test is not published"))
    assert client.get("/api/v1/tests/5", headers=HEADERS).json()["error"]["code"] == "CONFLICT"
    assert client.get("/api/v1/tests/5", headers=HEADERS).status_code == 409

    stub_service(client, InvalidInputError("time_limit_seconds is out of range"))
    r = client.get("/api/v1/tests/5", headers=HEADERS)
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "INVALID_INPUT"


def test_unknown_path_is_not_found(client):
    r = client.get("/api/v1/nothing")

    assert r.status_code == 404
    assert r.json()["error"]["code"] == "NOT_FOUND"


# --- 500: клиент не видит подробностей, в журнале полный текст с тем же requestId
def test_internal_error_is_hidden_and_logged(client, caplog):
    secret = 'relation "tests" does not exist'
    stub_service(client, RuntimeError(secret))
    caplog.set_level(logging.ERROR)

    r = client.get("/api/v1/tests/5", headers=HEADERS)

    assert r.status_code == 500
    error = r.json()["error"]
    assert error["code"] == "INTERNAL_ERROR"
    assert error["message"] == "internal server error"
    assert secret not in r.text
    assert error["requestId"] and error["requestId"] == r.headers["X-Request-ID"]

    logged = [rec for rec in caplog.records
              if getattr(rec, "request_id", None) == error["requestId"]
              and secret in rec.getMessage()]
    assert logged


# --- заголовок есть и в успешном ответе, и значения уникальны
def test_request_id_header_in_every_response(client):
    stub_service(client)
    first = client.get("/api/v1/tests", headers=HEADERS)
    second = client.get("/api/v1/tests", headers=HEADERS)

    assert first.status_code == 200
    assert first.headers["X-Request-ID"] != second.headers["X-Request-ID"]
