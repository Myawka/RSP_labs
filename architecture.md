# Проектирование архитектуры серверного приложения и предметной области

**1. Название проекта**
Онлайн-платформа тестирования
Краткое описание:
Веб-платформа для создания, проведения и анализа онлайн-тестирования. Система позволяет составителям создавать тесты и банки вопросов, а тестируемым — проходить тесты с ограничением времени, случайным выбором вопросов и автоматическим подсчётом результатов.

**2. Роли и Use Cases**

**Тестируемый**
Основные сценарии:
1.	Регистрация в системе. 
2.	Авторизация. 
3.	Просмотр доступных тестов. 
4.	Начало прохождения теста. 
5.	Получение случайного набора вопросов. 
6.	Ответ на вопросы. 
7.	Просмотр оставшегося времени. 
8.	Завершение тестирования. 
9.	Автоматический подсчёт результата. 
10.	Просмотр истории своих результатов. 
**Составитель тестов**
Основные сценарии:
1.	Авторизация. 
2.	Создание теста. 
3.	Редактирование теста. 
4.	Добавление вопросов. 
5.	Добавление вариантов ответов. 
6.	Указание правильных ответов. 
7.	Настройка длительности теста. 
8.	Настройка количества случайно выбираемых вопросов. 
9.	Публикация/снятие теста с публикации. 
10.	Просмотр результатов тестирования.


3. Сущности базы данных
Таблица	Назначение
users	Пользователи системы
tests	Тесты
questions	Вопросы банка
answer_options	Варианты ответов
test_questions	Связь тестов и вопросов
attempts	Попытки прохождения тестов
attempt_answers	Ответы пользователя
attempt_questions	Какие вопросы были выданы конкретной попытке

1NF
Все атрибуты содержат атомарные значения.
Например, варианты ответов не хранятся одной строкой:
"Москва; Санкт-Петербург; Казань"
Вместо этого каждый вариант является отдельной записью в answer_options.
2NF
Таблица test_questions имеет составной первичный ключ:
(test_id, question_id)
А атрибут question_order зависит от всей комбинации теста и вопроса.
3NF
В таблицах отсутствуют транзитивные зависимости.
Например, информация о пользователе хранится только в users, а в attempts используется: user_id, а не: user_id, username, email
Аналогично информация о тесте хранится в tests, информация о вопросе — в questions, информация о вариантах — в answer_options.

4. Основные сущности
Система содержит следующие основные сущности:
1.	User — пользователь системы. 
2.	Test — тест. 
3.	Question — вопрос. 
4.	AnswerOption — вариант ответа. 
5.	TestQuestion — связь теста и вопроса. 
6.	Attempt — попытка прохождения теста. 
7.	AttemptQuestion — вопрос конкретной попытки. 
8.	AttemptAnswer — ответ пользователя.

**5.1. ER-диаграмма**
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

5.2. C4 Container Diagram
Архитектура:
```
mermaid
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

**6. Особенности системы**
Таймер
Каждый тест имеет ограничение времени.
При начале попытки фиксируется время начала тестирования.
После истечения времени попытка автоматически завершается.
Случайный выбор вопросов
Тест содержит банк вопросов.
При начале каждой попытки система выбирает случайное количество вопросов,
указанное в настройках теста.
Выбранные вопросы сохраняются в таблице attempt_questions.
Подсчёт результата
После завершения попытки система сравнивает выбранные пользователем ответы
с правильными ответами и рассчитывает итоговый балл.

**7. Нормализация базы данных**
База данных находится в третьей нормальной форме (3NF).
- каждая таблица содержит атомарные значения; 
- отсутствуют повторяющиеся группы; 
- неключевые атрибуты зависят от полного первичного ключа; 
- отсутствуют транзитивные зависимости; 
связи многие-ко-многим вынесены в отдельные таблицы. 

**8. Индексы**
Для внешних ключей и часто используемых полей предусмотрены индексы:
	tests.author_id; 
	questions.author_id; 
	answer_options.question_id; 
	attempts.user_id; 
	attempts.test_id; 
	attempt_questions.question_id; 
	attempt_answers.attempt_id; 
	tests.is_published. 

**9. Основной сценарий прохождения теста**
1.	Тестируемый авторизуется. 
2.	Открывает список доступных тестов. 
3.	Выбирает тест. 
4.	Система создаёт новую попытку. 
5.	Из банка случайно выбираются вопросы. 
6.	Выбранные вопросы сохраняются в attempt_questions. 
7.	Запускается таймер. 
8.	Пользователь отвечает на вопросы. 
9.	Ответы сохраняются в attempt_answers. 
10.	Пользователь завершает тест либо время истекает. 
11.	Система подсчитывает результат. 
12.	Результат сохраняется в attempts. 
13.	Тестируемый видит итоговый результат.
