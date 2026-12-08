"""Сервис тестов (первая сущность): почти полностью передаёт вызовы репозиторию,
добавляя проверку входных данных."""
from __future__ import annotations

from internal.domain import Quiz, InvalidInputError
from internal.repository.interfaces import QuizRepository

MIN_TIME_LIMIT_SECONDS = 60
MAX_TIME_LIMIT_SECONDS = 8 * 60 * 60


def _validate(title: str, time_limit_seconds: int, questions_count: int) -> str:
    title = title.strip()
    if not title or len(title) > 255:
        raise InvalidInputError("title must be 1-255 characters")
    if not MIN_TIME_LIMIT_SECONDS <= time_limit_seconds <= MAX_TIME_LIMIT_SECONDS:
        raise InvalidInputError(
            f"time_limit_seconds must be between {MIN_TIME_LIMIT_SECONDS} "
            f"and {MAX_TIME_LIMIT_SECONDS}")
    if questions_count < 1:
        raise InvalidInputError("questions_count must be at least 1")
    return title


class QuizService:
    def __init__(self, quizzes: QuizRepository) -> None:
        self._quizzes = quizzes

    async def create(self, author_id: int, title: str, description: str | None,
                     time_limit_seconds: int, questions_count: int) -> Quiz:
        title = _validate(title, time_limit_seconds, questions_count)
        quiz = Quiz(author_id=author_id, title=title, description=description,
                    time_limit_seconds=time_limit_seconds,
                    questions_count=questions_count)
        await self._quizzes.create(quiz)
        return quiz

    async def get(self, quiz_id: int) -> Quiz:
        return await self._quizzes.get_by_id(quiz_id)  # NotFoundError, если нет

    async def list(self, limit: int, offset: int,
                   is_published: bool | None = None) -> list[Quiz]:
        return await self._quizzes.list(max(1, min(limit, 100)), max(offset, 0),
                                        is_published)

    async def update(self, quiz_id: int, title: str, description: str | None,
                     time_limit_seconds: int, questions_count: int,
                     is_published: bool) -> Quiz:
        title = _validate(title, time_limit_seconds, questions_count)
        quiz = await self._quizzes.get_by_id(quiz_id)  # NotFoundError, если нет
        quiz.title = title
        quiz.description = description
        quiz.time_limit_seconds = time_limit_seconds
        quiz.questions_count = questions_count
        quiz.is_published = is_published
        await self._quizzes.update(quiz)
        return await self._quizzes.get_by_id(quiz_id)

    async def delete(self, quiz_id: int) -> None:
        await self._quizzes.delete(quiz_id)
