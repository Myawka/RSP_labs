from __future__ import annotations

from datetime import datetime

from psycopg_pool import AsyncConnectionPool

from internal.domain import Attempt, NotFoundError
from .db import translate_errors

_COLUMNS = "id, test_id, user_id, started_at, finished_at, score, max_score, status"


def _to_attempt(row) -> Attempt:
    return Attempt(id=row[0], test_id=row[1], user_id=row[2], started_at=row[3],
                   finished_at=row[4], score=row[5], max_score=row[6], status=row[7])


class PgAttemptRepo:
    """Репозиторий попыток (таблица attempts)."""

    def __init__(self, pool: AsyncConnectionPool) -> None:
        self._pool = pool

    async def create(self, attempt: Attempt) -> None:
        q = """INSERT INTO attempts (test_id, user_id, started_at, max_score, status)
               VALUES (%s, %s, %s, %s, %s)
               RETURNING id"""
        with translate_errors():
            async with self._pool.connection() as conn:
                cur = await conn.execute(q, (
                    attempt.test_id, attempt.user_id, attempt.started_at,
                    attempt.max_score, attempt.status))
                row = await cur.fetchone()
        attempt.id = row[0]

    async def get_by_id(self, attempt_id: int) -> Attempt:
        q = f"SELECT {_COLUMNS} FROM attempts WHERE id = %s"
        with translate_errors():
            async with self._pool.connection() as conn:
                cur = await conn.execute(q, (attempt_id,))
                row = await cur.fetchone()
        if row is None:
            raise NotFoundError("attempt not found")
        return _to_attempt(row)

    async def has_active_attempt(self, user_id: int, test_id: int) -> bool:
        q = """SELECT EXISTS (
                   SELECT 1 FROM attempts
                   WHERE user_id = %s AND test_id = %s AND status = 'in_progress')"""
        with translate_errors():
            async with self._pool.connection() as conn:
                cur = await conn.execute(q, (user_id, test_id))
                row = await cur.fetchone()
        return bool(row[0])

    async def finish(self, attempt_id: int, status: str, score: int,
                     finished_at: datetime) -> None:
        q = """UPDATE attempts
               SET status = %s, score = %s, finished_at = %s
               WHERE id = %s"""
        with translate_errors():
            async with self._pool.connection() as conn:
                cur = await conn.execute(q, (status, score, finished_at, attempt_id))
                affected = cur.rowcount
        if affected == 0:
            raise NotFoundError("attempt not found")

    async def count_correct_answers(self, attempt_id: int) -> int:
        q = """SELECT count(*)
               FROM attempt_answers aa
               JOIN answer_options ao ON ao.id = aa.answer_option_id
               WHERE aa.attempt_id = %s AND ao.is_correct"""
        with translate_errors():
            async with self._pool.connection() as conn:
                cur = await conn.execute(q, (attempt_id,))
                row = await cur.fetchone()
        return int(row[0])
