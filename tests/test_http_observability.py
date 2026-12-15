"""Health check и журнал запросов на уровне HTTP (веб-слой, БД не нужна)."""
import json
import logging
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from internal.controller.dependencies import (
    get_auth_service, get_quiz_service,
)
from internal.controller.setup import configure_web
from internal.database.postgres import db
from internal.domain import ROLE_AUTHOR
from internal.security.passwords import PasswordHasher
from internal.security.tokens import TokenService
from internal.service.auth_service import AuthService
from internal.service.quiz_service import QuizService

from fakes import FakeQuizRepo, FakeUserRepo

TOKENS = TokenService("observability-secret-0123456789abcdef-0123456789", 3600)
HASHER = PasswordHasher()


class ListHandler(logging.Handler):
    def __init__(self):
        super().__init__()
        self.lines: list[str] = []

    def emit(self, record):
        self.lines.append(record.getMessage())


@pytest.fixture
def access_lines():
    logger = logging.getLogger("ACCESS")
    handler = ListHandler()
    logger.addHandler(handler)
    old_level = logger.level
    logger.setLevel(logging.INFO)
    yield handler.lines
    logger.removeHandler(handler)
    logger.setLevel(old_level)


@pytest.fixture
def client():
    app = FastAPI()
    configure_web(app)
    app.state.token_service = TOKENS
    users, quizzes = FakeUserRepo(), FakeQuizRepo()
    app.dependency_overrides[get_auth_service] = lambda: AuthService(users, HASHER, TOKENS)
    app.dependency_overrides[get_quiz_service] = lambda: QuizService(quizzes)
    return TestClient(app, raise_server_exceptions=False)


# --- Ф1: глубокая проверка БД
def test_health_is_up_when_database_answers(client, monkeypatch):
    async def db_up(timeout: float = 2.0):
        return True
    monkeypatch.setattr(db, "ping", db_up)

    r = client.get("/api/v1/health")

    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "UP" and body["db"] == "UP"
    assert "timestamp" in body


def test_health_is_503_when_database_is_down(client, monkeypatch):
    async def db_down(timeout: float = 2.0):
        return False
    monkeypatch.setattr(db, "ping", db_down)

    r = client.get("/api/v1/health")

    assert r.status_code == 503
    body = r.json()
    assert body["status"] == "DOWN" and body["db"] == "DOWN"


def test_health_needs_no_token_and_old_path_still_works(client, monkeypatch):
    async def db_up(timeout: float = 2.0):
        return True
    monkeypatch.setattr(db, "ping", db_up)

    assert client.get("/health").status_code == 200


# --- Ф2: журнал запросов в полной цепочке
def test_access_log_has_request_id_user_and_no_secrets(client, access_lines):
    client.post("/api/v1/auth/register",
                json={"username": "ivan", "email": "ivan@example.com", "password": "secret123"})
    login = client.post("/api/v1/auth/login",
                        json={"email": "ivan@example.com", "password": "secret123"})
    token = login.json()["access_token"]
    response = client.get("/api/v1/tests", headers={"Authorization": f"Bearer {token}"})

    entries = [json.loads(line) for line in access_lines]
    last = entries[-1]
    assert last["method"] == "GET" and last["path"] == "/api/v1/tests"
    assert last["status"] == 200
    assert last["userId"] == 1
    assert last["requestId"] == response.headers["X-Request-ID"]   # тот же идентификатор
    assert last["latency_ms"] >= 0

    everything = " ".join(access_lines)
    assert token not in everything
    assert "secret123" not in everything
    assert "bearer" not in everything.lower()


def test_failed_and_crashed_requests_are_logged_with_their_status(client, access_lines):
    client.get("/api/v1/tests")                      # без токена
    client.get("/api/v1/nothing")                    # неизвестный путь

    statuses = [json.loads(line)["status"] for line in access_lines]
    assert statuses == [401, 404]
