from __future__ import annotations

from psycopg_pool import AsyncConnectionPool

from internal.domain import Question, NotFoundError
from .db import translate_errors, normalize_page

_COLUMNS = "id, author_id, question_text, question_type, created_at"


def _to_question(row) -> Question:
    return Question(id=row[0], author_id=row[1], question_text=row[2],
                    question_type=row[3], created_at=row[4])


class PgQuestionRepo:
    """Репозиторий вопросов (таблица questions)."""

    def __init__(self, pool: AsyncConnectionPool) -> None:
        self._pool = pool

    async def create(self, question: Question) -> None:
        q = """INSERT INTO questions (author_id, question_text, question_type)
               VALUES (%s, %s, %s)
               RETURNING id, created_at"""
        with translate_errors():
            async with self._pool.connection() as conn:
                cur = await conn.execute(q, (
                    question.author_id, question.question_text, question.question_type))
                row = await cur.fetchone()
        question.id, question.created_at = row

    async def get_by_id(self, question_id: int) -> Question:
        q = f"SELECT {_COLUMNS} FROM questions WHERE id = %s"
        with translate_errors():
            async with self._pool.connection() as conn:
                cur = await conn.execute(q, (question_id,))
                row = await cur.fetchone()
        if row is None:
            raise NotFoundError("question not found")
        return _to_question(row)

    async def list(self, limit: int, offset: int) -> list[Question]:
        limit, offset = normalize_page(limit, offset)
        q = f"""SELECT {_COLUMNS} FROM questions
                ORDER BY created_at DESC, id DESC
                LIMIT %s OFFSET %s"""
        with translate_errors():
            async with self._pool.connection() as conn:
                cur = await conn.execute(q, (limit, offset))
                rows = await cur.fetchall()
        return [_to_question(r) for r in rows]

    async def delete(self, question_id: int) -> None:
        q = "DELETE FROM questions WHERE id = %s"
        with translate_errors():
            async with self._pool.connection() as conn:
                cur = await conn.execute(q, (question_id,))
                affected = cur.rowcount
        if affected == 0:
            raise NotFoundError("question not found")
