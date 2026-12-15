"""Модульные тесты AttemptService: бизнес-правила проверяются с заглушками
репозиториев и «замороженными» часами."""
from datetime import datetime, timedelta, timezone

import pytest

from internal.domain import (
    Actor, Quiz, NotFoundError, ConflictError, ForbiddenError,
    ROLE_EXAMINEE, ROLE_AUTHOR, IN_PROGRESS, FINISHED, EXPIRED,
)
from internal.service.attempt_service import AttemptService

from fakes import FakeAttemptRepo, FakeQuizRepo, FakeUserRepo

NOW = datetime(2027, 1, 15, 10, 0, tzinfo=timezone.utc)
USER_ID = 7
OWNER = Actor(USER_ID, ROLE_EXAMINEE)          # владелец попытки
STRANGER = Actor(99, ROLE_EXAMINEE)            # другой пользователь
AUTHOR = Actor(1, ROLE_AUTHOR)                 # роль author (аналог admin)


async def make_env(published: bool = True):
    """Заглушки: один пользователь и один тест на 10 минут (600 секунд)."""
    quizzes, users, attempts = FakeQuizRepo(), FakeUserRepo(), FakeAttemptRepo()
    users.add(USER_ID)
    quiz = Quiz(author_id=1, title="Python", time_limit_seconds=600,
                questions_count=5, is_published=published)
    await quizzes.create(quiz)
    return quizzes, users, attempts, quiz.id


def service(env, now: datetime = NOW) -> AttemptService:
    quizzes, users, attempts, _ = env
    return AttemptService(attempts, quizzes, users, clock=lambda: now)


# Нарушение бизнес-правила: неопубликованный тест -> ConflictError, ничего не сохранено
async def test_start_rejects_unpublished_quiz():
    env = await make_env(published=False)
    with pytest.raises(ConflictError):
        await service(env).start(USER_ID, env[3])
    assert env[2].create_calls == 0


# Успешный сценарий: время берётся из часов, max_score равен числу вопросов
async def test_start_success():
    env = await make_env()
    attempt = await service(env).start(USER_ID, env[3])

    assert attempt.id is not None
    assert attempt.status == IN_PROGRESS
    assert attempt.started_at == NOW
    assert attempt.max_score == 5


# Конфликт: вторая незавершённая попытка по тому же тесту
async def test_start_rejects_second_active_attempt():
    env = await make_env()
    await service(env).start(USER_ID, env[3])
    with pytest.raises(ConflictError):
        await service(env).start(USER_ID, env[3])
    assert env[2].create_calls == 1


# Связанные сущности: несуществующий тест и пользователь -> NotFoundError
async def test_start_unknown_quiz_or_user():
    env = await make_env()
    with pytest.raises(NotFoundError):
        await service(env).start(USER_ID, 999)
    with pytest.raises(NotFoundError):
        await service(env).start(user_id=555, quiz_id=env[3])


# Успешное завершение: статус, балл и время завершения
async def test_finish_success():
    env = await make_env()
    attempt = await service(env).start(USER_ID, env[3])
    env[2].correct_answers = 4

    later = NOW + timedelta(minutes=5)           # в пределах 10 минут
    result = await service(env, later).finish(attempt.id, OWNER)

    assert result.status == FINISHED
    assert result.score == 4
    assert result.finished_at == later


# Повторное завершение -> ConflictError
async def test_finish_twice_conflicts():
    env = await make_env()
    attempt = await service(env).start(USER_ID, env[3])
    await service(env, NOW + timedelta(minutes=1)).finish(attempt.id, OWNER)
    with pytest.raises(ConflictError):
        await service(env, NOW + timedelta(minutes=2)).finish(attempt.id, OWNER)


# Правило, зависящее от времени: после лимита попытка помечается expired, ответ 409
async def test_finish_after_time_limit_marks_expired():
    env = await make_env()
    attempt = await service(env).start(USER_ID, env[3])

    too_late = NOW + timedelta(minutes=11)       # лимит 10 минут
    with pytest.raises(ConflictError):
        await service(env, too_late).finish(attempt.id, OWNER)

    saved = await env[2].get_by_id(attempt.id)
    assert saved.status == EXPIRED


# Владение ресурсом: чужую попытку нельзя ни получить, ни завершить -> ForbiddenError
async def test_stranger_cannot_get_or_finish_foreign_attempt():
    env = await make_env()
    attempt = await service(env).start(USER_ID, env[3])

    with pytest.raises(ForbiddenError):
        await service(env).get(attempt.id, STRANGER)
    with pytest.raises(ForbiddenError):
        await service(env).finish(attempt.id, STRANGER)

    saved = await env[2].get_by_id(attempt.id)
    assert saved.status == IN_PROGRESS            # чужое действие ничего не изменило


# Владелец и роль author имеют доступ
async def test_owner_and_author_can_get_attempt():
    env = await make_env()
    attempt = await service(env).start(USER_ID, env[3])

    assert (await service(env).get(attempt.id, OWNER)).id == attempt.id
    assert (await service(env).get(attempt.id, AUTHOR)).id == attempt.id
