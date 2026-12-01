import pytest

from internal.domain import (
    User, Quiz, Question,
    NotFoundError, AlreadyExistsError, ConflictError, InvalidInputError,
)
from internal.repository.postgres import PgUserRepo, PgQuizRepo, PgQuestionRepo

from conftest import uniq

pytestmark = pytest.mark.integration

MISSING_ID = 2**62  # заведомо несуществующий идентификатор


# 1. Создание и чтение записи (id и created_at заполняет СУБД)
async def test_user_create_and_get(pool):
    repo = PgUserRepo(pool)
    user = User(email=f"{uniq('user')}@example.com", username=uniq("user"),
                password_hash="hash")
    await repo.create(user)
    try:
        assert user.id is not None
        assert user.created_at is not None

        got = await repo.get_by_id(user.id)
        assert got.email == user.email
        assert got.role == "examinee"  # DEFAULT из миграции
    finally:
        await repo.delete(user.id)


# 2. Чтение несуществующей записи -> NotFoundError
async def test_get_missing_returns_not_found(pool):
    with pytest.raises(NotFoundError):
        await PgUserRepo(pool).get_by_id(MISSING_ID)


# 3. Повторное создание с тем же уникальным значением -> AlreadyExistsError
async def test_user_duplicate_email(pool):
    repo = PgUserRepo(pool)
    email = f"{uniq('dup')}@example.com"
    first = User(email=email, username=uniq("dup1"), password_hash="hash")
    await repo.create(first)
    try:
        second = User(email=email, username=uniq("dup2"), password_hash="hash")
        with pytest.raises(AlreadyExistsError):
            await repo.create(second)
    finally:
        await repo.delete(first.id)


# 4. Постраничная выборка возвращает не больше limit записей
async def test_question_pagination(pool, author):
    repo = PgQuestionRepo(pool)
    for i in range(3):
        await repo.create(Question(author_id=author.id, question_text=f"Question {i}"))

    page = await repo.list(limit=2, offset=0)
    assert len(page) == 2

    huge = await repo.list(limit=1000, offset=0)  # limit ограничивается сверху (100)
    assert len(huge) <= 100


# 5. Удаление записи и последующее чтение -> NotFoundError
async def test_quiz_delete_then_get(pool, author):
    repo = PgQuizRepo(pool)
    quiz = Quiz(author_id=author.id, title=uniq("quiz"),
                time_limit_seconds=600, questions_count=5)
    await repo.create(quiz)

    await repo.delete(quiz.id)
    with pytest.raises(NotFoundError):
        await repo.get_by_id(quiz.id)
    with pytest.raises(NotFoundError):  # повторное удаление: 0 затронутых строк
        await repo.delete(quiz.id)


# 6. SQL-инъекция в get_by_email -> NotFoundError, данные не раскрываются
async def test_user_get_by_email_sql_injection(pool, author):
    # в таблице есть хотя бы один пользователь (author)
    with pytest.raises(NotFoundError):
        await PgUserRepo(pool).get_by_email("' OR '1'='1")


# 7. Update изменяет запись; Update несуществующей -> NotFoundError
async def test_quiz_update(pool, author):
    repo = PgQuizRepo(pool)
    quiz = Quiz(author_id=author.id, title=uniq("quiz"),
                time_limit_seconds=600, questions_count=5)
    await repo.create(quiz)

    quiz.title = "Renamed"
    quiz.is_published = True
    await repo.update(quiz)

    got = await repo.get_by_id(quiz.id)
    assert got.title == "Renamed"
    assert got.is_published is True
    assert got.updated_at >= got.created_at

    ghost = Quiz(id=MISSING_ID, author_id=author.id, title="x",
                 time_limit_seconds=60, questions_count=1)
    with pytest.raises(NotFoundError):
        await repo.update(ghost)


# 8. Нарушение CHECK -> InvalidInputError
async def test_quiz_check_violation(pool, author):
    quiz = Quiz(author_id=author.id, title=uniq("bad"),
                time_limit_seconds=-5, questions_count=5)
    with pytest.raises(InvalidInputError):
        await PgQuizRepo(pool).create(quiz)


# 9. Нарушение внешнего ключа (ON DELETE RESTRICT) -> ConflictError
async def test_delete_user_with_quizzes_conflict(pool, author):
    await PgQuizRepo(pool).create(Quiz(
        author_id=author.id, title=uniq("quiz"),
        time_limit_seconds=600, questions_count=5))
    with pytest.raises(ConflictError):
        await PgUserRepo(pool).delete(author.id)
