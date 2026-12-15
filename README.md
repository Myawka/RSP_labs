# Онлайн-платформа тестирования

Сервер на FastAPI + PostgreSQL. Слои: контроллер (HTTP) -> сервис (бизнес-правила) ->
репозиторий (SQL). Подробнее: `ARCHITECTURE.md`.

## Запуск

    cp .env.example .env          # задать свой пароль (латиница и цифры)
    docker compose up --build -d
    docker compose ps -a
    curl.exe -i http://localhost:8080/health

Swagger UI: http://localhost:8080/docs

Остановка: `docker compose down` (данные сохраняются), `docker compose down -v` (полный сброс).

## ЛР 5. PostgreSQL, миграции, Docker Compose
Миграции лежат в `migrations/` и применяются сервисом `migrate` при каждом `docker compose up`.

## ЛР 6. Слой доступа к данным
Интеграционные тесты репозиториев (нужна тестовая БД `app_test`, см. `TESTING.md`):

    $env:TEST_DATABASE_URL = "postgresql://app_user:change_me123@localhost:5432/app_test"
    pytest -v -m integration

## ЛР 7. Сервисный слой и CRUD
Запуск приложения: `docker compose up --build -d`.

Модульные тесты сервисов (БД и веб-сервер не нужны):

    pip install -r requirements.txt -r requirements-dev.txt
    pytest -v -m "not integration"

Аутентификация пока заменена заголовком `X-User-Id` (id существующего пользователя).

## ЛР 8. Валидация входных данных и централизованная обработка ошибок
Запуск приложения: `docker compose up --build -d`.

Тесты на уровне HTTP (веб-слой с заглушкой сервиса, БД не нужна):

    pip install -r requirements.txt -r requirements-dev.txt
    pytest -v -m "not integration"

Формат ошибок: `{"error": {"code", "message", "details", "requestId", "timestamp"}}`,
идентификатор запроса также приходит в заголовке `X-Request-ID` и записывается в журнал.
Подробности: `ARCHITECTURE.md` (раздел 11) и `openapi.yaml`.

## ЛР 9. Аутентификация и авторизация (JWT, роли)
Перед запуском добавьте в `.env` секрет и срок жизни токена (шаблон в `.env.example`):

    python -c "import secrets; print(secrets.token_hex(32))"   # значение для JWT_SECRET
    JWT_SECRET=<сгенерированное значение>
    JWT_TTL=3600

Запуск: `docker compose up --build -d`. Публичны только `/health`, `/api/v1/auth/register`, `/api/v1/auth/login`.
Роль `author` (аналог admin) назначается в БД:

    docker compose exec db psql -U app_user -d app_db -c "UPDATE users SET role='author' WHERE email='author@example.com';"

Тесты (БД не нужна): `pytest -v -m "not integration"`.
