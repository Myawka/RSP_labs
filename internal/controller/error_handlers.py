"""Единое место преобразования ошибок в HTTP-ответы.
Формат тела соответствует схеме ErrorResponse из openapi.yaml: code, message, timestamp."""
import logging
from datetime import datetime, timezone
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from internal.domain import (
    NotFoundError,
    AlreadyExistsError,
    ConflictError,
    InvalidInputError,
)

logger = logging.getLogger("HTTP")

# доменная ошибка -> (HTTP-статус, код ошибки в теле)
_DOMAIN_ERRORS = [
    (NotFoundError, 404, "NOT_FOUND"),
    (AlreadyExistsError, 409, "ALREADY_EXISTS"),
    (ConflictError, 409, "CONFLICT"),
    (InvalidInputError, 400, "INVALID_INPUT"),
]


def _body(code: str, message: str) -> dict:
    return {"code": code, "message": message,
            "timestamp": datetime.now(timezone.utc).isoformat()}


def _domain_handler(status_code: int, code: str):
    async def handler(request: Request, exc: Exception):
        return JSONResponse(status_code=status_code, content=_body(code, str(exc)))
    return handler


def _validation_message(exc: RequestValidationError) -> str:
    parts = []
    for e in exc.errors():
        loc = ".".join(str(p) for p in e["loc"] if p not in ("body", "query", "path"))
        parts.append(f"{loc}: {e['msg']}" if loc else e["msg"])
    return "; ".join(parts)


async def _validation_handler(request: Request, exc: RequestValidationError):
    # неверный тип или формат данных запроса -> 400 (а не 422 по умолчанию)
    return JSONResponse(status_code=400,
                        content=_body("INVALID_INPUT", _validation_message(exc)))


async def _http_exception_handler(request: Request, exc: StarletteHTTPException):
    code = "UNAUTHORIZED" if exc.status_code == 401 else \
        HTTPStatus(exc.status_code).phrase.upper().replace(" ", "_")
    return JSONResponse(status_code=exc.status_code,
                        content=_body(code, str(exc.detail)))


async def _unexpected_handler(request: Request, exc: Exception):
    # подробности только в лог, клиенту общее сообщение
    logger.exception("unexpected error: %s", exc)
    return JSONResponse(status_code=500,
                        content=_body("INTERNAL_ERROR", "internal server error"))


def register_error_handlers(app: FastAPI) -> None:
    for exc_type, status_code, code in _DOMAIN_ERRORS:
        app.add_exception_handler(exc_type, _domain_handler(status_code, code))
    app.add_exception_handler(RequestValidationError, _validation_handler)
    app.add_exception_handler(StarletteHTTPException, _http_exception_handler)
    app.add_exception_handler(Exception, _unexpected_handler)
