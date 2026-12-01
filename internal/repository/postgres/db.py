"""Общий код репозиториев: преобразование ошибок СУБД и нормализация пагинации."""
from __future__ import annotations

from contextlib import contextmanager

import psycopg
from psycopg import errors as pgerr

from internal.domain.errors import (
    AlreadyExistsError,
    ConflictError,
    InvalidInputError,
)

MAX_LIMIT = 100
DEFAULT_LIMIT = 20


def map_error(err: psycopg.Error) -> Exception:
    """Преобразует ошибку драйвера в доменную ошибку."""
    constraint = err.diag.constraint_name or ""
    detail = constraint or err.diag.message_primary or str(err)

    if isinstance(err, pgerr.UniqueViolation):            # SQLSTATE 23505
        return AlreadyExistsError(f"already exists: {detail}")
    if isinstance(err, pgerr.ForeignKeyViolation):        # SQLSTATE 23503
        return ConflictError(f"conflict: {detail}")
    if isinstance(err, (pgerr.CheckViolation,             # SQLSTATE 23514
                        pgerr.InvalidTextRepresentation)):  # SQLSTATE 22P02
        return InvalidInputError(f"invalid input: {detail}")
    return RuntimeError(f"database error: {err}")          # прочие: сеть, таймаут и т.д.


@contextmanager
def translate_errors():
    """with translate_errors(): ... — ошибки psycopg становятся доменными."""
    try:
        yield
    except psycopg.Error as e:
        raise map_error(e) from e  # исходная ошибка сохраняется в __cause__


def normalize_page(limit: int, offset: int) -> tuple[int, int]:
    """limit ограничивается сверху, чтобы клиент не мог запросить всю таблицу."""
    if limit <= 0 or limit > MAX_LIMIT:
        limit = DEFAULT_LIMIT
    if offset < 0:
        offset = 0
    return limit, offset
