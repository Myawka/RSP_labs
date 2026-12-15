"""Сквозной (End-to-End) интеграционный тест главного бизнес-сценария по HTTP на реальной БД.
Нужна тестовая БД с применёнными миграциями и переменная TEST_DATABASE_URL (см. README)."""
import os
import uuid
from contextlib import asynccontextmanager

import psycopg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from psycopg_pool import AsyncConnectionPool

from internal.controller.setup import configure_web
from internal.repository.postgres import (
    PgAttemptRepo, PgQuestionRepo, PgQuizRepo, PgUserRepo,
)
from internal.security.passwords import PasswordHasher
from internal.security.tokens import TokenService

pytestmark = pytest.mark.integration

SECRET = "e2e-secret-0123456789abcdef-0123456789abcdef"


def build_app(dsn: str) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # пул создаётся внутри цикла событий приложения: так он работает с TestClient
        pool = AsyncConnectionPool(dsn, min_size=1, max_size=5, open=False, timeout=5)
        await pool.open()
        await pool.wait(timeout=10)
        app.state.user_repo = PgUserRepo(pool)
        app.state.quiz_repo = PgQuizRepo(pool)
        app.state.question_repo = PgQuestionRepo(pool)
        app.state.attempt_repo = PgAttemptRepo(pool)
        app.state.password_hasher = PasswordHasher()
        app.state.token_service = TokenService(SECRET, 3600)
        yield
        await pool.close()

    app = FastAPI(lifespan=lifespan)
    configure_web(app)
    return app


def test_full_business_scenario():
    dsn = os.getenv("TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("TEST_DATABASE_URL is not set")

    email = f"e2e-{uuid.uuid4().hex[:10]}@example.com"
    credentials = {"email": email, "password": "StrongPass123"}
    user_id = None

    try:
        with TestClient(build_app(dsn)) as client:
            # 1. Регистрация (роль examinee), повторная регистрация -> 409
            registered = client.post("/api/v1/auth/register",
                                     json={"username": "e2e-user", **credentials})
            assert registered.status_code == 201
            user_id = registered.json()["id"]
            assert "password" not in registered.text and "password_hash" not in registered.text
            assert client.post("/api/v1/auth/register",
                               json={"username": "e2e-user2", **credentials}).status_code == 409

            # 2. Роль author назначается в БД; без токена доступа нет
            with psycopg.connect(dsn, autocommit=True) as conn:
                conn.execute("UPDATE users SET role = 'author' WHERE id = %s", (user_id,))
            assert client.get("/api/v1/tests").status_code == 401

            # 3. Вход -> токен
            login = client.post("/api/v1/auth/login", json=credentials)
            assert login.status_code == 200
            auth = {"Authorization": f"Bearer {login.json()['access_token']}"}

            # 4. Создание теста (201 + Location); ошибка бизнес-правила -> 400
            quiz = {"title": "E2E quiz", "time_limit_seconds": 600, "questions_count": 5}
            created = client.post("/api/v1/tests", json=quiz, headers=auth)
            assert created.status_code == 201
            quiz_id = created.json()["id"]
            assert created.headers["Location"] == f"/api/v1/tests/{quiz_id}"
            too_short = client.post("/api/v1/tests", headers=auth,
                                    json={**quiz, "time_limit_seconds": 30, "questions_count": 1})
            assert too_short.status_code == 400
            assert too_short.json()["error"]["code"] == "INVALID_INPUT"

            # 5. Чтение карточки и списка
            card = client.get(f"/api/v1/tests/{quiz_id}", headers=auth)
            assert card.status_code == 200 and card.json()["title"] == "E2E quiz"
            listing = client.get("/api/v1/tests?limit=100", headers=auth)
            assert quiz_id in [item["id"] for item in listing.json()]

            # 6. Конфликт: неопубликованный тест нельзя проходить
            attempts_url = f"/api/v1/tests/{quiz_id}/attempts"
            assert client.post(attempts_url, headers=auth).status_code == 409

            # 7. Публикация -> попытка; вторая незавершённая попытка -> 409
            published = client.put(f"/api/v1/tests/{quiz_id}", headers=auth,
                                   json={**quiz, "is_published": True})
            assert published.status_code == 200 and published.json()["is_published"] is True
            attempt = client.post(attempts_url, headers=auth)
            assert attempt.status_code == 201
            attempt_id = attempt.json()["id"]
            assert client.post(attempts_url, headers=auth).status_code == 409

            # 8. Завершение попытки; повторное завершение -> 409
            finished = client.post(f"/api/v1/attempts/{attempt_id}/finish", headers=auth)
            assert finished.status_code == 200 and finished.json()["status"] == "finished"
            assert client.post(f"/api/v1/attempts/{attempt_id}/finish", headers=auth).status_code == 409

            # 9. Удаление: тест с попытками удалить нельзя (409), без попыток можно (204 -> 404)
            assert client.delete(f"/api/v1/tests/{quiz_id}", headers=auth).status_code == 409
            second = client.post("/api/v1/tests", json=quiz, headers=auth).json()["id"]
            assert client.delete(f"/api/v1/tests/{second}", headers=auth).status_code == 204
            assert client.get(f"/api/v1/tests/{second}", headers=auth).status_code == 404
    finally:
        # уборка: тестовая БД не засоряется
        if user_id is not None:
            with psycopg.connect(dsn, autocommit=True) as conn:
                conn.execute("DELETE FROM attempts WHERE user_id = %s", (user_id,))
                conn.execute("DELETE FROM tests WHERE author_id = %s", (user_id,))
                conn.execute("DELETE FROM users WHERE id = %s", (user_id,))
