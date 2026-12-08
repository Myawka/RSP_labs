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

```mermaid
erDiagram
    users {
        BIGINT id PK
        VARCHAR(50) username
        VARCHAR(255) email
        VARCHAR(255) password_hash
        ENUM role
        TIMESTAMP created_at
    }

    tests {
        BIGINT id PK
        BIGINT author_id FK
        VARCHAR(255) title
        TEXT description
        INT time_limit_seconds
        INT questions_count
        TINYINT is_published
        TIMESTAMP created_at
        TIMESTAMP updated_at
    }

    questions {
        BIGINT id PK
        BIGINT author_id FK
        TEXT question_text
        ENUM question_type
        TIMESTAMP created_at
    }

    answer_options {
        BIGINT id PK
        BIGINT question_id FK
        TEXT option_text
        TINYINT is_correct
    }

    attempts {
        BIGINT id PK
        BIGINT test_id FK
        BIGINT user_id FK
        TIMESTAMP started_at
        TIMESTAMP finished_at
        INT score
        INT max_score
        ENUM status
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
        TIMESTAMP answered_at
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
    Backend[Backend Service<br/>PHP / API]

    %% Базы данных
    DB[(MySQL<br/>Database)]
    Cache[(Redis)]

    %% Связи
    Tester -- HTTPS --> WebClient
    Author -- HTTPS --> WebClient

    WebClient -- REST API --> Backend

    Backend -- SQL --> DB
    Backend -- Redis --> Cache

```

### 6. Особенности системы
Таймер:
1. Каждый тест имеет ограничение времени.
2. При начале попытки фиксируется время начала тестирования.
3. После истечения времени попытка автоматически завершается.
4. Случайный выбор вопросов:
5. Тест содержит банк вопросов.
6. При начале каждой попытки система выбирает случайное количество вопросов, указанное в настройках теста.
7. Выбранные вопросы сохраняются в таблице attempt_questions.

Подсчёт результата:

После завершения попытки система сравнивает выбранные пользователем ответы с правильными ответами и рассчитывает итоговый балл.

### 7. Нормализация базы данных
База данных находится в третьей нормальной форме (3NF):

- каждая таблица содержит атомарные значения;
- отсутствуют повторяющиеся группы;
- неключевые атрибуты зависят от полного первичного ключа;
- отсутствуют транзитивные зависимости;
- связи многие-ко-многим вынесены в отдельные таблицы.

### 8. Индексы
Для внешних ключей и часто используемых полей предусмотрены индексы:

- tests.author_id;
- questions.author_id;
- answer_options.question_id;
- attempts.user_id;
- attempts.test_id;
- attempt_questions.question_id;
- attempt_answers.attempt_id;
- tests.is_published.

### 9. Основной сценарий прохождения теста
1. Тестируемый авторизуется.
2. Открывает список доступных тестов.
3. Выбирает тест.
4. Система создаёт новую попытку.
5.Из банка случайно выбираются вопросы.
6.Выбранные вопросы сохраняются в attempt_questions.
7. Запускается таймер.
8. Пользователь отвечает на вопросы.
9.  Ответы сохраняются в attempt_answers.
10. Пользователь завершает тест либо время истекает.
11. Система подсчитывает результат.
12. Результат сохраняется в attempts.
13. Тестируемый видит итоговый результат.
