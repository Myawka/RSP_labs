from __future__ import annotations

from psycopg_pool import AsyncConnectionPool

from internal.domain import Quiz, NotFoundError
from .db import translate_errors, normalize_page

_COLUMNS = ("id, author_id, title, description, time_limit_seconds, "
            "questions_count, is_published, created_at, updated_at")


def _to_quiz(row) -> Quiz:
    return Quiz(id=row[0], author_id=row[1], title=row[2], description=row[3],
                time_limit_seconds=row[4], questions_count=row[5],
                is_published=row[6], created_at=row[7], updated_at=row[8])


class PgQuizRepo:
    """Репозиторий тестов (таблица tests)."""

    def __init__(self, pool: AsyncConnectionPool) -> None:
        self._pool = pool

    async def create(self, quiz: Quiz) -> None:
        q = """INSERT INTO tests (author_id, title, description,
                                  time_limit_seconds, questions_count, is_published)
               VALUES (%s, %s, %s, %s, %s, %s)
               RETURNING id, created_at, updated_at"""
        with translate_errors():
            async with self._pool.connection() as conn:
                cur = await conn.execute(q, (
                    quiz.author_id, quiz.title, quiz.description,
                    quiz.time_limit_seconds, quiz.questions_count, quiz.is_published))
                row = await cur.fetchone()
        quiz.id, quiz.created_at, quiz.updated_at = row

    async def get_by_id(self, quiz_id: int) -> Quiz:
        q = f"SELECT {_COLUMNS} FROM tests WHERE id = %s"
        with translate_errors():
            async with self._pool.connection() as conn:
                cur = await conn.execute(q, (quiz_id,))
                row = await cur.fetchone()
        if row is None:
            raise NotFoundError("quiz not found")
        return _to_quiz(row)

    async def list(self, limit: int, offset: int,
                   is_published: bool | None = None) -> list[Quiz]:
        limit, offset = normalize_page(limit, offset)
        # два статических запроса: значения только через параметры, текст SQL не склеивается
        if is_published is None:
            q = f"""SELECT {_COLUMNS} FROM tests
                    ORDER BY created_at DESC, id DESC
                    LIMIT %s OFFSET %s"""
            params = (limit, offset)
        else:
            q = f"""SELECT {_COLUMNS} FROM tests
                    WHERE is_published = %s
                    ORDER BY created_at DESC, id DESC
                    LIMIT %s OFFSET %s"""
            params = (is_published, limit, offset)
        with translate_errors():
            async with self._pool.connection() as conn:
                cur = await conn.execute(q, params)
                rows = await cur.fetchall()
        return [_to_quiz(r) for r in rows]

    async def update(self, quiz: Quiz) -> None:
        q = """UPDATE tests
               SET title = %s, description = %s, time_limit_seconds = %s,
                   questions_count = %s, is_published = %s, updated_at = now()
               WHERE id = %s"""
        with translate_errors():
            async with self._pool.connection() as conn:
                cur = await conn.execute(q, (
                    quiz.title, quiz.description, quiz.time_limit_seconds,
                    quiz.questions_count, quiz.is_published, quiz.id))
                affected = cur.rowcount
        if affected == 0:  # 0 затронутых строк: такой записи нет
            raise NotFoundError("quiz not found")

    async def delete(self, quiz_id: int) -> None:
        q = "DELETE FROM tests WHERE id = %s"
        with translate_errors():
            async with self._pool.connection() as conn:
                cur = await conn.execute(q, (quiz_id,))
                affected = cur.rowcount
        if affected == 0:
            raise NotFoundError("quiz not found")
