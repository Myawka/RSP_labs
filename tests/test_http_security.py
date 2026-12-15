"""Тесты аутентификации и авторизации на уровне HTTP: веб-слой + настоящие сервисы,
репозитории заменены заглушками в памяти (БД не нужна)."""
import re
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from internal.controller.dependencies import (
    get_attempt_service, get_auth_service, get_quiz_service,
)
from internal.controller.setup import configure_web
from internal.domain import Attempt, ROLE_AUTHOR, ROLE_EXAMINEE
from internal.security.passwords import PasswordHasher
from internal.security.tokens import TokenService
from internal.service.attempt_service import AttemptService
from internal.service.auth_service import AuthService
from internal.service.quiz_service import QuizService

from fakes import FakeAttemptRepo, FakeQuizRepo, FakeUserRepo

SECRET = "http-security-secret-0123456789abcdef-0123456789"
TOKENS = TokenService(SECRET, 3600)
HASHER = PasswordHasher()
NOW = datetime(2027, 1, 15, 10, 0, tzinfo=timezone.utc)

REGISTER = {"username": "ivan", "email": "ivan@example.com", "password": "secret123"}
QUIZ = {"title": "Python", "time_limit_seconds": 600, "questions_count": 5}

PUBLIC = {
    ("GET", "/health"),
    ("GET", "/api/v1/health"),
    ("POST", "/api/v1/auth/register"),
    ("POST", "/api/v1/auth/login"),
}


def bearer(user_id: int, role: str) -> dict:
    return {"Authorization": f"Bearer {TOKENS.issue(user_id, role)[0]}"}


@pytest.fixture
def env():
    app = FastAPI()
    configure_web(app)
    app.state.token_service = TOKENS

    users, quizzes, attempts = FakeUserRepo(), FakeQuizRepo(), FakeAttemptRepo()
    app.dependency_overrides[get_auth_service] = lambda: AuthService(users, HASHER, TOKENS)
    app.dependency_overrides[get_quiz_service] = lambda: QuizService(quizzes)
    app.dependency_overrides[get_attempt_service] = \
        lambda: AttemptService(attempts, quizzes, users, lambda: NOW)

    client = TestClient(app, raise_server_exceptions=False)
    return SimpleNamespace(client=client, users=users, quizzes=quizzes, attempts=attempts)


# --- П1, П2: регистрация
def test_register_returns_user_without_password(env):
    r = env.client.post("/api/v1/auth/register", json=REGISTER)

    assert r.status_code == 201
    body = r.json()
    assert body["email"] == "ivan@example.com"
    assert body["role"] == ROLE_EXAMINEE
    assert "password" not in body and "password_hash" not in body
    assert "secret123" not in r.text


def test_register_same_email_is_conflict(env):
    env.client.post("/api/v1/auth/register", json=REGISTER)
    r = env.client.post("/api/v1/auth/register", json={**REGISTER, "username": "other"})

    assert r.status_code == 409
    assert r.json()["error"]["code"] == "CONFLICT"


def test_register_rejects_short_password(env):
    r = env.client.post("/api/v1/auth/register", json={**REGISTER, "password": "short"})

    assert r.status_code == 400
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"
    assert r.json()["error"]["details"][0]["field"] == "password"


# --- П3, П4: вход
def test_login_success_returns_token_with_id_and_role(env):
    env.client.post("/api/v1/auth/register", json=REGISTER)
    r = env.client.post("/api/v1/auth/login",
                        json={"email": REGISTER["email"], "password": REGISTER["password"]})

    assert r.status_code == 200
    body = r.json()
    actor = TOKENS.parse(body["access_token"])
    assert actor.user_id == 1 and actor.role == ROLE_EXAMINEE
    assert body["expires_in"] == 3600


def test_login_errors_have_the_same_message(env):
    env.client.post("/api/v1/auth/register", json=REGISTER)
    wrong_password = env.client.post("/api/v1/auth/login",
                                     json={"email": REGISTER["email"], "password": "wrong-pass"})
    unknown_email = env.client.post("/api/v1/auth/login",
                                    json={"email": "nobody@example.com", "password": "secret123"})

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json()["error"]["code"] == "UNAUTHORIZED"
    assert wrong_password.json()["error"]["message"] == unknown_email.json()["error"]["message"]


# --- П5, П6: нет токена и плохой токен
def test_protected_endpoint_without_token_is_401(env):
    r = env.client.get("/api/v1/tests")

    assert r.status_code == 401
    assert r.json()["error"]["code"] == "UNAUTHORIZED"
    assert r.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize("header", [
    "Bearer invalid.token",                     # мусор
    "Basic dXNlcjpwYXNz",                       # не та схема
])
def test_broken_authorization_header_is_401(env, header):
    r = env.client.get("/api/v1/tests", headers={"Authorization": header})
    assert r.status_code == 401


def test_expired_and_foreign_tokens_are_401(env):
    past = datetime.now(timezone.utc) - timedelta(hours=2)
    expired, _ = TokenService(SECRET, 3600, clock=lambda: past).issue(1, ROLE_AUTHOR)
    foreign, _ = TokenService("another-secret-0123456789abcdef-0123456789", 3600).issue(1, ROLE_AUTHOR)

    for token in (expired, foreign):
        r = env.client.get("/api/v1/tests", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 401


# --- П7, П8: роли (RBAC)
def test_examinee_cannot_create_test_but_author_can(env):
    forbidden = env.client.post("/api/v1/tests", json=QUIZ, headers=bearer(1, ROLE_EXAMINEE))
    assert forbidden.status_code == 403
    assert forbidden.json()["error"]["code"] == "FORBIDDEN"

    created = env.client.post("/api/v1/tests", json=QUIZ, headers=bearer(2, ROLE_AUTHOR))
    assert created.status_code == 201
    assert created.json()["author_id"] == 2          # автор берётся из токена
    assert created.headers["Location"].startswith("/api/v1/tests/")


def test_examinee_can_read_tests_but_not_delete(env):
    assert env.client.get("/api/v1/tests", headers=bearer(1, ROLE_EXAMINEE)).status_code == 200
    r = env.client.delete("/api/v1/tests/1", headers=bearer(1, ROLE_EXAMINEE))
    assert r.status_code == 403


# --- П9: владение ресурсом (Ownership)
async def test_foreign_attempt_is_forbidden_for_user_but_open_for_owner_and_author(env):
    attempt = Attempt(test_id=1, user_id=1, started_at=NOW, max_score=5)
    await env.attempts.create(attempt)
    url = f"/api/v1/attempts/{attempt.id}"

    assert env.client.get(url, headers=bearer(1, ROLE_EXAMINEE)).status_code == 200   # владелец
    stranger = env.client.get(url, headers=bearer(2, ROLE_EXAMINEE))                  # чужой
    assert stranger.status_code == 403
    assert stranger.json()["error"]["code"] == "FORBIDDEN"
    assert env.client.get(url, headers=bearer(3, ROLE_AUTHOR)).status_code == 200     # автор


# --- публичные и защищённые маршруты
def test_every_route_requires_token_except_public_ones(env):
    checked = 0
    for route in env.client.app.routes:
        if not isinstance(route, APIRoute):
            continue
        path = re.sub(r"\{[^}]+\}", "1", route.path)
        for method in route.methods:
            r = env.client.request(method, path)
            if (method, path) in PUBLIC:
                assert r.status_code != 401, f"{method} {path} must be public"
            else:
                assert r.status_code == 401, f"{method} {path} is not protected"
            checked += 1
    assert checked >= 12
