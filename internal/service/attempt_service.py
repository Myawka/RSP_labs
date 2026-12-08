"""Сервис попыток (вторая сущность): здесь живут бизнес-правила.
Сервис ничего не знает ни о HTTP, ни о SQL: он получает репозитории и часы извне."""
from __future__ import annotations

from datetime import timedelta

from internal.domain import (
    Attempt, ConflictError, IN_PROGRESS, FINISHED, EXPIRED,
)
from internal.repository.interfaces import (
    AttemptRepository, QuizRepository, UserRepository,
)
from internal.service.clock import Clock


class AttemptService:
    def __init__(self, attempts: AttemptRepository, quizzes: QuizRepository,
                 users: UserRepository, clock: Clock) -> None:
        self._attempts = attempts
        self._quizzes = quizzes
        self._users = users
        self._clock = clock

    async def start(self, user_id: int, quiz_id: int) -> Attempt:
        # Правило 1: тест должен существовать (иначе NotFoundError -> 404)
        quiz = await self._quizzes.get_by_id(quiz_id)

        # Правило 2 (состояние системы): нельзя проходить неопубликованный тест
        if not quiz.is_published:
            raise ConflictError("test is not published")

        # Правило 3: пользователь должен существовать (иначе 404)
        await self._users.get_by_id(user_id)

        # Правило 4 (состояние системы): одна незавершённая попытка на тест
        if await self._attempts.has_active_attempt(user_id, quiz_id):
            raise ConflictError("user already has an active attempt for this test")

        attempt = Attempt(test_id=quiz_id, user_id=user_id,
                          started_at=self._clock(), max_score=quiz.questions_count)
        await self._attempts.create(attempt)
        return attempt

    async def get(self, attempt_id: int) -> Attempt:
        return await self._attempts.get_by_id(attempt_id)

    async def finish(self, attempt_id: int) -> Attempt:
        attempt = await self._attempts.get_by_id(attempt_id)

        # Правило 5: завершить можно только незавершённую попытку (повтор -> 409)
        if attempt.status != IN_PROGRESS:
            raise ConflictError(f"attempt is already {attempt.status}")

        quiz = await self._quizzes.get_by_id(attempt.test_id)
        now = self._clock()

        # Правило 6 (зависит от времени): время на тест вышло
        deadline = attempt.started_at + timedelta(seconds=quiz.time_limit_seconds)
        if now > deadline:
            await self._attempts.finish(attempt.id, EXPIRED, attempt.score, now)
            raise ConflictError("time limit exceeded, attempt expired")

        correct = await self._attempts.count_correct_answers(attempt.id)
        score = min(correct, attempt.max_score)  # балл не больше максимума (CHECK в БД)
        await self._attempts.finish(attempt.id, FINISHED, score, now)

        attempt.status = FINISHED
        attempt.score = score
        attempt.finished_at = now
        return attempt
