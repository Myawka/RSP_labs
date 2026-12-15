# Онлайн-платформа тестирования

Серверное приложение (REST API) для создания и прохождения онлайн-тестов с ограничением времени.
Итоговый проект по дисциплине «Разработка серверных приложений» (ЛР №1–10).

## 1. Описание варианта

**Роли**

| Роль | Что может |
| :--- | :--- |
| `examinee` (Тестируемый) | Регистрироваться, входить, просматривать тесты, проходить их, видеть **только свои** попытки |
| `author` (Составитель тестов) | Всё то же, а также создавать, изменять и удалять тесты; видеть любые попытки |

Регистрация создаёт роль `examinee`; роль `author` назначается в БД (см. раздел 5).

**Основной сценарий:** регистрация → вход (JWT) → автор создаёт и публикует тест → тестируемый начинает попытку → завершает её → получает результат.

**Реализовано:** регистрация и вход, JWT и роли, CRUD тестов, попытки (начать, получить, завершить) с бизнес-правилами, валидация данных, единый формат ошибок, health check, журнал запросов.
**Не реализовано (ограничения):** приём ответов на вопросы, банк вопросов и случайный выбор вопросов в попытке (таблицы в БД есть), автоматическое завершение попытки по таймеру (время проверяется при завершении).

## 2. Стек технологий

Python 3.11, FastAPI, Pydantic v2, PostgreSQL 16, psycopg 3 (асинхронный пул соединений), golang-migrate (миграции), argon2-cffi (хэширование паролей), PyJWT, Docker Compose; тесты: pytest, pytest-asyncio, httpx.

## 3. Архитектура

```
Клиент → Контроллер (HTTP, DTO) → Сервис (бизнес-правила) → Репозиторий (SQL) → PostgreSQL
```

```
my_cmd/app/main.py          точка входа, сборка приложения
internal/
├── controller/             маршруты, проверка токена и ролей, единый обработчик ошибок
├── service/                бизнес-логика (не знает про HTTP и SQL)
├── repository/             интерфейсы и реализация для PostgreSQL
├── domain/                 модели и доменные ошибки
├── models/                 DTO запросов и ответов (валидация)
├── security/               хэширование паролей, JWT
├── middleware/             X-Request-ID, журнал запросов
├── database/, config/      пул соединений, конфигурация
migrations/                 SQL-миграции (up/down)
tests/                      модульные, HTTP, интеграционные и сквозной тесты
openapi.yaml                контракт API
```

Подробнее: [ARCHITECTURE.md](ARCHITECTURE.md) (ER-диаграмма, слои, ошибки, безопасность, наблюдаемость).

## 4. Переменные окружения

Шаблон: `.env.example`. Рабочий `.env` в репозиторий не попадает.

| Переменная | Обязательна | По умолчанию | Назначение |
| :--- | :--- | :--- | :--- |
| `DB_USER`, `DB_PASSWORD`, `DB_NAME` | да | — | Доступ к PostgreSQL (пароль только из латиницы и цифр) |
| `DB_HOST_PORT` | нет | 5432 | Порт PostgreSQL на вашем компьютере |
| `HTTP_PORT` | нет | 8080 | Порт API на вашем компьютере |
| `JWT_SECRET` | да | — | Секрет подписи токенов, **не менее 32 символов** |
| `JWT_TTL` | нет | 3600 | Срок жизни токена, секунды |
| `APP_NAME`, `APP_ENV`, `VERSION` | нет | см. `config.py` | Сведения о приложении |
| `DB_HOST`, `DB_PORT`, `DB_MAX_CONNS` | — | задаются в `docker-compose.yml` | Подключение приложения к БД внутри Docker (`db`, 5432, размер пула 10) |
| `TEST_DATABASE_URL` | только для интеграционных тестов | — | Адрес тестовой БД |

## 5. Запуск через Docker Compose

Нужны Docker Desktop (Compose v2) и Git.

```bash
git clone <адрес репозитория>
cd <папка проекта>
cp .env.example .env        # PowerShell: copy-item .env.example .env
docker compose up --build -d
docker compose ps -a        # db healthy, migrate Exited (0), app Up (healthy)
curl -i http://localhost:8080/api/v1/health
```

Чистый перезапуск (удаляет данные БД):

```bash
docker compose down -v && docker compose up --build -d
# PowerShell 5.1: docker compose down -v; docker compose up --build -d
```

`.env.example` содержит демонстрационный `JWT_SECRET`; для реального использования замените его:
`python -c "import secrets; print(secrets.token_hex(32))"`.

Swagger UI: http://localhost:8080/docs (кнопка Authorize принимает токен из `/auth/login`).

**Назначение роли author** (после регистрации пользователя):

```bash
docker compose exec db psql -U app_user -d app_db -c "UPDATE users SET role='author' WHERE email='author@example.com';"
```

**Остановка:** `docker compose down` (данные сохраняются), `docker compose down -v` (полный сброс).

## 6. Тесты

Без БД (модульные, HTTP-слоя, контракт OpenAPI):

```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest -v -m "not integration"
```

**Все тесты одной командой** (включая интеграционные и сквозной; нужна тестовая БД):

```bash
docker compose up -d
docker compose exec db psql -U app_user -d app_db -c "CREATE DATABASE app_test;"
docker compose run --rm migrate -path=/migrations -database "postgres://app_user:change_me123@db:5432/app_test?sslmode=disable" up
export TEST_DATABASE_URL="postgresql://app_user:change_me123@localhost:5432/app_test"   # PowerShell: $env:TEST_DATABASE_URL = "..."
pytest -v
```

Если `app_test` уже есть, второй шаг можно пропустить. При `DB_HOST_PORT` не 5432 замените порт в адресе. Без `TEST_DATABASE_URL` интеграционные тесты пропускаются (`skipped`).

## 7. Эндпоинты

Базовый адрес: `http://localhost:8080/api/v1`. Полное описание: [openapi.yaml](openapi.yaml).

| Метод и путь | Доступ | Успех | Ошибки |
| :--- | :--- | :--- | :--- |
| `GET /health` | публичный | 200 (`UP`) | 503 (`DOWN`) |
| `POST /auth/register` | публичный | 201 | 400, 409 |
| `POST /auth/login` | публичный | 200 | 400, 401 |
| `GET /tests`, `GET /tests/{id}` | любой с токеном | 200 | 400, 401, 404 |
| `POST /tests` | `author` | 201 + `Location` | 400, 401, 403, 409 |
| `PUT /tests/{id}` | `author` | 200 | 400, 401, 403, 404 |
| `DELETE /tests/{id}` | `author` | 204 | 401, 403, 404, 409 |
| `POST /tests/{id}/attempts` | любой с токеном | 201 + `Location` | 401, 404, 409 |
| `GET /attempts/{id}` | владелец или `author` | 200 | 401, 403, 404 |
| `POST /attempts/{id}/finish` | владелец или `author` | 200 | 401, 403, 404, 409 |

**Формат ошибки** (одинаков для всех ошибок; для 500 клиент получает только общее сообщение):

```json
{"error": {"code": "VALIDATION_ERROR", "message": "request validation failed",
  "details": [{"field": "title", "issue": "String should have at least 1 character"}],
  "requestId": "946e6624-40bc-4e56-abe0-5ddc60f16423", "timestamp": "2026-12-15T10:00:00Z"}}
```

Коды: `VALIDATION_ERROR`, `MALFORMED_JSON`, `INVALID_INPUT` (400), `UNAUTHORIZED` (401), `FORBIDDEN` (403), `NOT_FOUND` (404), `CONFLICT` (409), `INTERNAL_ERROR` (500).
Каждый ответ содержит заголовок `X-Request-ID`.

## 8. Примеры запросов (curl)

PowerShell: используйте `curl.exe`, а тела запросов кладите в файлы (`--data-binary "@file.json"`).

```bash
API=http://localhost:8080/api/v1

# регистрация и вход
curl -i -X POST $API/auth/register -H "Content-Type: application/json" \
  -d '{"username":"ivan","email":"ivan@example.com","password":"secret123"}'
TOKEN=$(curl -s -X POST $API/auth/login -H "Content-Type: application/json" \
  -d '{"email":"ivan@example.com","password":"secret123"}' | python -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

# защищённый запрос
curl -i $API/tests -H "Authorization: Bearer $TOKEN"

# создание теста (роль author)
curl -i -X POST $API/tests -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"title":"Python","time_limit_seconds":600,"questions_count":5}'

# начало попытки по опубликованному тесту, затем завершение
curl -i -X POST $API/tests/1/attempts -H "Authorization: Bearer $TOKEN"
curl -i -X POST $API/attempts/1/finish -H "Authorization: Bearer $TOKEN"
```

## 9. Журналы и диагностика

```bash
docker compose logs --tail=20 app
```

На каждый HTTP-запрос приложение пишет одну JSON-строку: `requestId`, `method`, `path`, `status`, `latency_ms`, `userId`. Заголовок `Authorization`, токены, пароли и строка запроса в журнал не попадают. По `requestId` из ответа об ошибке 500 в журнале приложения находится полный текст ошибки и стек вызовов.

`docker compose ps -a` показывает здоровье контейнеров: `db` проверяется через `pg_isready`, `app` через `/api/v1/health`.

## 10. Типичные проблемы

| Симптом | Причина | Решение |
| :--- | :--- | :--- |
| `port is already allocated` | Порт 5432 занят локальным PostgreSQL | `DB_HOST_PORT=5433` в `.env` |
| `app` сразу завершается, в логе про `JWT_SECRET` | Не задан или короче 32 символов | Задайте `JWT_SECRET` в `.env` |
| `password authentication failed` после смены `.env` | Пароль применяется только к пустому тому | `docker compose down -v` |
| `Dirty database version` | Миграция упала на середине | Исправить SQL, `docker compose down -v` |
| Вход выдаёт 401 для старых пользователей | Пароль в БД не argon2-хэш | Зарегистрировать пользователя заново |
