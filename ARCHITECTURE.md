# Проектирование архитектуры серверного приложения и предметной области

## 1. Название проекта
**Онлайн-платформа тестирования**
**Краткое описание:** Веб-платформа для создания, проведения и анализа онлайн-тестирования. Система позволяет составителям создавать тесты и банки вопросов, а тестируемым — проходить тесты с ограничением времени, случайным выбором вопросов и автоматическим подсчётом результатов.

## 2. Роли и Use Cases

### Тестируемый
Основные сценарии:
- Регистрация в системе.
- Авторизация.
- Просмотр доступных тестов.
- Начало прохождения теста.
- Получение случайного набора вопросов.
- Ответ на вопросы.
- Просмотр оставшегося времени.
- Завершение тестирования.
- Автоматический подсчёт результата.
- Просмотр истории своих результатов.

### Составитель тестов
Основные сценарии:
- Авторизация.
- Создание теста.
- Редактирование теста.
- Добавление вопросов.
- Добавление вариантов ответов.
- Указание правильных ответов.
- Настройка длительности теста.
- Настройка количества случайно выбираемых вопросов.
- Публикация/снятие теста с публикации.
- Просмотр результатов тестирования.

## 3. Сущности базы данных
| Таблица | Назначение |
| :--- | :--- |
| `users` | Пользователи системы |
| `tests` | Тесты |
| `questions` | Вопросы банка |
| `answer_options` | Варианты ответов |
| `test_questions` | Связь тестов и вопросов |
| `attempts` | Попытки прохождения тестов |
| `attempt_answers` | Ответы пользователя |
| `attempt_questions` | Какие вопросы были выданы конкретной попытке |

## 4. Нормализация
- **1NF:** Все атрибуты содержат атомарные значения. Например, варианты ответов не хранятся одной строкой: "Москва; Санкт-Петербург; Казань". Вместо этого каждый вариант является отдельной записью в `answer_options`.
- **2NF:** Таблица `test_questions` имеет составной первичный ключ: `(test_id, question_id)`. А атрибут `question_order` зависит от всей комбинации теста и вопроса.
- **3NF:** В таблицах отсутствуют транзитивные зависимости. Например, информация о пользователе хранится только в `users`, а в `attempts` используется `user_id`, а не `user_id, username, email`. Аналогично информация о тесте хранится в `tests`, информация о вопросе — в `questions`, информация о вариантах — в `answer_options`.

## 5. Основные сущности
Система содержит следующие основные сущности:
- **User** — пользователь системы.
- **Test** — тест.
- **Question** — вопрос.
- **AnswerOption** — вариант ответа.
- **TestQuestion** — связь теста и вопроса.
- **Attempt** — попытка прохождения теста.
- **AttemptQuestion** — вопрос конкретной попытки.
- **AttemptAnswer** — ответ пользователя.

### 5.1. ER-диаграмма
Типы столбцов приведены в соответствии с миграцией для PostgreSQL (`migrations/000001_init_schema.up.sql`): перечисления (`ENUM`) реализованы как `VARCHAR` с ограничением `CHECK`, логические значения — тип `BOOLEAN`, время — `TIMESTAMPTZ`.

```mermaid
erDiagram
    users {
        BIGINT id PK
        VARCHAR(50) username
        VARCHAR(255) email
        VARCHAR(255) password_hash
        VARCHAR(20) role
        TIMESTAMPTZ created_at
    }

    tests {
        BIGINT id PK
        BIGINT author_id FK
        VARCHAR(255) title
        TEXT description
        INT time_limit_seconds
        INT questions_count
        BOOLEAN is_published
        TIMESTAMPTZ created_at
        TIMESTAMPTZ updated_at
    }

    questions {
        BIGINT id PK
        BIGINT author_id FK
        TEXT question_text
        VARCHAR(20) question_type
        TIMESTAMPTZ created_at
    }

    answer_options {
        BIGINT id PK
        BIGINT question_id FK
        TEXT option_text
        BOOLEAN is_correct
    }

    attempts {
        BIGINT id PK
        BIGINT test_id FK
        BIGINT user_id FK
        TIMESTAMPTZ started_at
        TIMESTAMPTZ finished_at
        INT score
        INT max_score
        VARCHAR(20) status
    }

    test_questions {
        BIGINT test_id FK
        BIGINT question_id FK
        INT question_order
    }

    attempt_answers {
        BIGINT id PK
        BIGINT attempt_id FK
        BIGINT question_id FK
        BIGINT answer_option_id FK
        TIMESTAMPTZ answered_at
    }

    attempt_questions {
        BIGINT attempt_id FK
        BIGINT question_id FK
        INT question_number
    }

    %% Связи
    users ||--o{ tests : "author_id"
    users ||--o{ questions : "author_id"
    users ||--o{ attempts : "user_id"
    tests ||--o{ test_questions : "test_id"
    questions ||--o{ test_questions : "question_id"
    questions ||--o{ answer_options : "question_id"
    tests ||--o{ attempts : "test_id"
    attempts ||--o{ attempt_questions : "attempt_id"
    questions ||--o{ attempt_questions : "question_id"
    attempts ||--o{ attempt_answers : "attempt_id"
    questions ||--o{ attempt_answers : "question_id"
    answer_options ||--o{ attempt_answers : "answer_option_id"
```

### 5.2. C4 Container Diagram

```mermaid
flowchart TD
    %% Пользователи
    Tester[Тестируемый]
    Author[Составитель тестов]

    %% Клиентская часть
    WebClient[Web Client<br/>HTML/CSS/JS]

    %% Серверная часть
    Backend[Backend Service<br/>Python / FastAPI]

    %% База данных
    DB[(PostgreSQL<br/>Database)]

    %% Связи
    Tester -- HTTPS --> WebClient
    Author -- HTTPS --> WebClient

    WebClient -- REST API --> Backend

    Backend -- SQL --> DB
```
Сервер и база данных запускаются совместно средствами Docker Compose (сервисы `db`, `migrate`, `app`).

## 6. Особенности системы

**Таймер:**
1. Каждый тест имеет ограничение времени (`tests.time_limit_seconds`).
2. При начале попытки фиксируется время начала тестирования (`attempts.started_at`).
3. Если попытку пытаются завершить после истечения времени, она получает статус `expired`, а запрос отклоняется с ошибкой конфликта (409). Автоматическое завершение по таймеру фоновой задачей в текущей версии не реализовано.

**Случайный выбор вопросов:**
1. Тест содержит банк вопросов.
2. При начале каждой попытки система выбирает случайное количество вопросов, указанное в настройках теста.
3. Выбранные вопросы сохраняются в таблице `attempt_questions`.

**Подсчёт результата:**
После завершения попытки система сравнивает выбранные пользователем ответы с правильными ответами и рассчитывает итоговый балл.

## 7. Нормализация базы данных
База данных находится в третьей нормальной форме (3NF):

- каждая таблица содержит атомарные значения;
- отсутствуют повторяющиеся группы;
- неключевые атрибуты зависят от полного первичного ключа;
- отсутствуют транзитивные зависимости;
- связи многие-ко-многим вынесены в отдельные таблицы.

## 8. Индексы
Для внешних ключей и часто используемых полей предусмотрены индексы:

- `tests.author_id`;
- `questions.author_id`;
- `answer_options.question_id`;
- `attempts.user_id`;
- `attempts.test_id`;
- `attempt_questions.question_id`;
- `attempt_answers.attempt_id`;
- `tests.is_published`.

Дополнительно создан частичный уникальный индекс `uq_attempts_one_active` на `attempts (user_id, test_id) WHERE status = 'in_progress'`: у пользователя не может быть двух незавершённых попыток по одному тесту, в том числе при параллельных запросах (миграция `000002`).

## 9. Основной сценарий прохождения теста
1. Тестируемый авторизуется.
2. Открывает список доступных тестов.
3. Выбирает тест.
4. Система создаёт новую попытку.
5. Из банка случайно выбираются вопросы.
6. Выбранные вопросы сохраняются в `attempt_questions`.
7. Запускается таймер.
8. Пользователь отвечает на вопросы.
9. Ответы сохраняются в `attempt_answers`.
10. Пользователь завершает тест либо время истекает.
11. Система подсчитывает результат.
12. Результат сохраняется в `attempts`.
13. Тестируемый видит итоговый результат.

## 10. Слои серверного приложения

```mermaid
flowchart LR
    Client[Клиент] -- HTTP/JSON --> C[Контроллер<br/>internal/controller]
    C -- DTO --> S[Сервис<br/>internal/service]
    S -- интерфейс --> R[Репозиторий<br/>internal/repository]
    R -- SQL --> DB[(PostgreSQL)]
```

| Слой | Каталог | Отвечает за | Не должен |
| :--- | :--- | :--- | :--- |
| Транспортный (контроллер) | `internal/controller`, DTO в `internal/models` | Разбор запроса в DTO, вызов сервиса, выбор кода ответа (201 + `Location`, 204), формирование JSON | Содержать SQL и бизнес-правила |
| Бизнес-логика (сервис) | `internal/service` | Бизнес-правила, порядок действий, вызов репозиториев | Знать об HTTP |
| Доступ к данным (репозиторий) | `internal/repository` (интерфейсы) и `internal/repository/postgres` (реализация) | SQL-запросы, преобразование ошибок СУБД | Принимать бизнес-решения |
| Домен | `internal/domain` | Доменные модели и доменные ошибки | Зависеть от драйвера БД и HTTP |

**Внедрение зависимостей.** Репозитории создаются один раз на пуле соединений в `cmd/app/main.py`, сервисы собираются из них в `internal/controller/dependencies.py`. Источник времени (`internal/service/clock.py`) передаётся в сервис как зависимость, поэтому правила, зависящие от времени, проверяются в тестах при «замороженных» часах.

**Преобразование ошибок** выполняется в одном месте — `internal/controller/error_handlers.py` (см. раздел 11).

Контракт API описан в `openapi.yaml`.

## 11. Валидация входных данных и обработка ошибок (ЛР №8)

### 11.1. Уровни проверки данных

| Уровень | Что проверяется | Пример в проекте |
| :--- | :--- | :--- |
| DTO (транспортный слой) | Формат: обязательность, длина строк, диапазоны чисел, типы, формат email, связь двух полей, запрет неизвестных полей | `title` 1–255 символов; `questions_count` ≥ 1; `time_limit_seconds` ≥ `questions_count * 5` |
| Сервис | Бизнес-правила, зависящие от времени и состояния системы | время на тест от 60 до 28800 секунд; нельзя начать попытку по неопубликованному тесту |
| База данных | Ограничения целостности — последний рубеж | `CHECK (time_limit_seconds > 0)`, `UNIQUE (email)` |

### 11.2. Правила валидации DTO

| DTO | Поле | Правило |
| :--- | :--- | :--- |
| `CreateTestRequest`, `UpdateTestRequest` | `title` | обязательно, после обрезки пробелов 1–255 символов |
| | `description` | необязательно, до 5000 символов |
| | `questions_count` | обязательно, целое число от 1 до 2147483647 (строка `"5"` и `true` не принимаются) |
| | `time_limit_seconds` | обязательно, целое от 1 до 2147483647; не меньше `questions_count * 5` |
| `UpdateTestRequest` | `is_published` | логическое значение, по умолчанию `false` |
| `RegisterRequest` | `username` | обязательно, 3–50 символов |
| | `email` | обязательно, формат email |
| | `password` | обязательно, 8–72 символа |
| `LoginRequest` | `email`, `password` | обязательны, формат email; пароль 1–72 символа |
| все DTO запросов | неизвестные поля | отклоняются (`extra="forbid"`) |
| параметры | `limit` | от 1 до 100 |
| | `offset` | не меньше 0 |
| | `id` в пути | целое число от 1 |
| | заголовок `X-User-Id` | целое число от 1 (временная замена аутентификации) |

### 11.3. Формат ответа об ошибке

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "request validation failed",
    "details": [ { "field": "title", "issue": "String should have at least 1 character" } ],
    "requestId": "946e6624-40bc-4e56-abe0-5ddc60f16423",
    "timestamp": "2026-12-09T13:44:07Z"
  }
}
```

| Код | Статус | Когда возникает |
| :--- | :--- | :--- |
| `VALIDATION_ERROR` | 400 | Нарушены правила DTO, параметров пути или запроса |
| `MALFORMED_JSON` | 400 | Неверный синтаксис JSON, неверный тип значения, неизвестное поле |
| `INVALID_INPUT` | 400 | Нарушено бизнес-правило (`InvalidInputError` из сервиса) |
| `NOT_FOUND` | 404 | Ресурс не найден или неизвестный путь (`NotFoundError`) |
| `CONFLICT` | 409 | Конфликт (`ConflictError`, `AlreadyExistsError`) |
| `INTERNAL_ERROR` | 500 | Любая непредвиденная ошибка; клиенту только общее сообщение |

Ошибки фреймворка (405, 415) возвращаются с кодом, совпадающим с названием статуса.

### 11.4. Компоненты

| Компонент | Файл | Назначение |
| :--- | :--- | :--- |
| Промежуточное ПО | `internal/middleware/request_id.py` | Присваивает запросу идентификатор до обработчика, кладёт его в заголовок `X-Request-ID` и в каждую строку журнала |
| Обработчик ошибок | `internal/controller/error_handlers.py` | Единственное место, где формируются ответы об ошибках |
| Разбор ошибок валидации | `internal/controller/validation_errors.py` | Определяет код (`VALIDATION_ERROR` или `MALFORMED_JSON`) и список `details` |
| DTO | `internal/models/` | Правила валидации рядом с полями |

Полный текст непредвиденной ошибки и стек вызовов пишутся только в журнал вместе с `requestId`; клиент по этому идентификатору обращается к администратору.
