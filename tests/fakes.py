"""Заглушки репозиториев для модульных тестов сервисов: данные хранятся в памяти,
ни БД, ни веб-сервер не нужны."""
import copy
from datetime import datetime, timezone

from internal.domain import (
    Quiz, User, Attempt, NotFoundError, AlreadyExistsError, IN_PROGRESS,
)


class FakeQuizRepo:
    def __init__(self):
        self.items: dict[int, Quiz] = {}
        self._next = 1

    async def create(self, quiz: Quiz) -> None:
        quiz.id = self._next
        self._next += 1
        quiz.created_at = quiz.updated_at = datetime.now(timezone.utc)
        self.items[quiz.id] = copy.copy(quiz)

    async def get_by_id(self, quiz_id: int) -> Quiz:
        if quiz_id not in self.items:
            raise NotFoundError("quiz not found")
        return copy.copy(self.items[quiz_id])

    async def list(self, limit: int, offset: int,
                   is_published: bool | None = None) -> list[Quiz]:
        rows = sorted(self.items.values(), key=lambda q: q.id, reverse=True)
        if is_published is not None:
            rows = [q for q in rows if q.is_published == is_published]
        return [copy.copy(q) for q in rows[offset:offset + limit]]

    async def update(self, quiz: Quiz) -> None:
        if quiz.id not in self.items:
            raise NotFoundError("quiz not found")
        self.items[quiz.id] = copy.copy(quiz)

    async def delete(self, quiz_id: int) -> None:
        if self.items.pop(quiz_id, None) is None:
            raise NotFoundError("quiz not found")


class FakeUserRepo:
    def __init__(self):
        self.items: dict[int, User] = {}
        self._next = 1

    def add(self, user_id: int) -> None:
        self.items[user_id] = User(id=user_id, email=f"u{user_id}@example.com",
                                   username=f"u{user_id}", password_hash="hash")

    async def create(self, user: User) -> None:
        if any(u.email == user.email for u in self.items.values()):
            raise AlreadyExistsError("resource already exists")
        while self._next in self.items:
            self._next += 1
        user.id = self._next
        user.created_at = datetime.now(timezone.utc)
        self.items[user.id] = user

    async def get_by_id(self, user_id: int) -> User:
        if user_id not in self.items:
            raise NotFoundError("user not found")
        return self.items[user_id]

    async def get_by_email(self, email: str) -> User:
        for u in self.items.values():
            if u.email == email:
                return u
        raise NotFoundError("user not found")


class FakeAttemptRepo:
    def __init__(self):
        self.items: dict[int, Attempt] = {}
        self.create_calls = 0
        self.correct_answers = 0   # что вернёт count_correct_answers
        self._next = 1

    async def create(self, attempt: Attempt) -> None:
        self.create_calls += 1
        attempt.id = self._next
        self._next += 1
        self.items[attempt.id] = copy.copy(attempt)

    async def get_by_id(self, attempt_id: int) -> Attempt:
        if attempt_id not in self.items:
            raise NotFoundError("attempt not found")
        return copy.copy(self.items[attempt_id])

    async def has_active_attempt(self, user_id: int, test_id: int) -> bool:
        return any(a.user_id == user_id and a.test_id == test_id
                   and a.status == IN_PROGRESS for a in self.items.values())

    async def finish(self, attempt_id, status, score, finished_at) -> None:
        a = self.items[attempt_id]
        a.status, a.score, a.finished_at = status, score, finished_at

    async def count_correct_answers(self, attempt_id: int) -> int:
        return self.correct_answers
