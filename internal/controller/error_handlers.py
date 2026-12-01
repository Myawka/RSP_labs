"""Доменная ошибка -> HTTP-статус. Это задача HTTP-слоя, а не репозитория."""
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from internal.domain import (
    NotFoundError,
    AlreadyExistsError,
    ConflictError,
    InvalidInputError,
)

_STATUS = [
    (NotFoundError, 404),
    (AlreadyExistsError, 409),
    (ConflictError, 409),
    (InvalidInputError, 400),
]


def _make_handler(status_code: int):
    async def handler(request: Request, exc: Exception):
        return JSONResponse(status_code=status_code, content={"detail": str(exc)})
    return handler


def register_error_handlers(app: FastAPI) -> None:
    for exc_type, status_code in _STATUS:
        app.add_exception_handler(exc_type, _make_handler(status_code))
