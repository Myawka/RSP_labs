import asyncio
import os
import sys
import uuid

import pytest
import pytest_asyncio
from psycopg_pool import AsyncConnectionPool

from internal.domain import User
from internal.repository.postgres import PgUserRepo

# psycopg (async) не работает с ProactorEventLoop, который в Windows используется по умолчанию
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def uniq(prefix: str) -> str:
    """Уникальное значение, чтобы тесты не конфликтовали с данными в таблицах."""
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


@pytest_asyncio.fixture
async def pool():
    dsn = os.getenv("TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("TEST_DATABASE_URL is not set")
    p = AsyncConnectionPool(dsn, min_size=1, max_size=5, open=False)
    await p.open()
    await p.wait(timeout=10)
    yield p
    await p.close()


@pytest_asyncio.fixture
async def author(pool):
    """Пользователь-автор. После теста удаляются его тесты, вопросы и он сам."""
    user = User(email=f"{uniq('author')}@example.com", username=uniq("author"),
                password_hash="hash", role="author")
    await PgUserRepo(pool).create(user)
    yield user
    async with pool.connection() as conn:
        await conn.execute("DELETE FROM tests WHERE author_id = %s", (user.id,))
        await conn.execute("DELETE FROM questions WHERE author_id = %s", (user.id,))
        await conn.execute("DELETE FROM users WHERE id = %s", (user.id,))
