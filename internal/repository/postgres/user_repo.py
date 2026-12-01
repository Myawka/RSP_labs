from __future__ import annotations

from psycopg_pool import AsyncConnectionPool

from internal.domain import User, NotFoundError
from .db import translate_errors, normalize_page

_COLUMNS = "id, email, username, password_hash, role, created_at"


def _to_user(row) -> User:
    return User(id=row[0], email=row[1], username=row[2],
                password_hash=row[3], role=row[4], created_at=row[5])


class PgUserRepo:
    def __init__(self, pool: AsyncConnectionPool) -> None:
        self._pool = pool

    async def create(self, user: User) -> None:
        q = """INSERT INTO users (email, username, password_hash, role)
               VALUES (%s, %s, %s, %s)
               RETURNING id, created_at"""
        with translate_errors():
            async with self._pool.connection() as conn:
                cur = await conn.execute(
                    q, (user.email, user.username, user.password_hash, user.role))
                row = await cur.fetchone()
        user.id, user.created_at = row

    async def get_by_id(self, user_id: int) -> User:
        q = f"SELECT {_COLUMNS} FROM users WHERE id = %s"
        with translate_errors():
            async with self._pool.connection() as conn:
                cur = await conn.execute(q, (user_id,))
                row = await cur.fetchone()
        if row is None:
            raise NotFoundError("user not found")
        return _to_user(row)

    async def get_by_email(self, email: str) -> User:
        q = f"SELECT {_COLUMNS} FROM users WHERE email = %s"
        with translate_errors():
            async with self._pool.connection() as conn:
                cur = await conn.execute(q, (email,))
                row = await cur.fetchone()
        if row is None:
            raise NotFoundError("user not found")
        return _to_user(row)

    async def list(self, limit: int, offset: int) -> list[User]:
        limit, offset = normalize_page(limit, offset)
        q = f"""SELECT {_COLUMNS} FROM users
                ORDER BY created_at DESC, id DESC
                LIMIT %s OFFSET %s"""
        with translate_errors():
            async with self._pool.connection() as conn:
                cur = await conn.execute(q, (limit, offset))
                rows = await cur.fetchall()
        return [_to_user(r) for r in rows]

    async def delete(self, user_id: int) -> None:
        q = "DELETE FROM users WHERE id = %s"
        with translate_errors():
            async with self._pool.connection() as conn:
                cur = await conn.execute(q, (user_id,))
                affected = cur.rowcount
        if affected == 0:
            raise NotFoundError("user not found")
