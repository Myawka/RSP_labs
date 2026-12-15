"""Единственное место, где ошибки превращаются в HTTP-ответы.
Формат ответа:
{"error": {"code", "message", "details": [{"field", "issue"}], "requestId", "timestamp"}}"""
import logging
from datetime import datetime, timezone
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from internal.controller.validation_errors import classify
from internal.domain import (
    NotFoundError,
    AlreadyExistsError,
    ConflictError,
    InvalidInputError,
    UnauthorizedError,
    ForbiddenError,
)

logger = logging.getLogger("HTTP")

INTERNAL_MESSAGE = "internal server error"

# доменная ошибка -> (HTTP-статус, код ошибки)
_DOMAIN_ERRORS = [
    (NotFoundError, 404, "NOT_FOUND"),
    (AlreadyExistsError, 409, "CONFLICT"),
    (ConflictError, 409, "CONFLICT"),
    (InvalidInputError, 400, "INVALID_INPUT"),
    (UnauthorizedError, 401, "UNAUTHORIZED"),
    (ForbiddenError, 403, "FORBIDDEN"),
]


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "-")


def _response(request: Request, status_code: int, code: str, message: str,
              details: list[dict] | None = None,
              headers: dict[str, str] | None = None) -> JSONResponse:
    request_id = _request_id(request)
    body = {"error": {
        "code": code,
        "message": message,
        "details": details or [],
        "requestId": request_id,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }}
    return JSONResponse(status_code=status_code, content=body,
                        headers={**(headers or {}), "X-Request-ID": request_id})


def _domain_handler(status_code: int, code: str):
    async def handler(request: Request, exc: Exception):
        # исходная причина (например, имя ограничения БД) остаётся только в журнале
        logger.info("%s: %s (cause: %r)", type(exc).__name__, exc, exc.__cause__)
        # для 401 по стандарту сообщаем, какая схема аутентификации ожидается
        headers = {"WWW-Authenticate": "Bearer"} if status_code == 401 else None
        return _response(request, status_code, code, str(exc), headers=headers)
    return handler


async def _validation_handler(request: Request, exc: RequestValidationError):
    code, message, details = classify(exc.errors())
    return _response(request, 400, code, message, details)


async def _unexpected_handler(request: Request, exc: Exception):
    # полный текст и стек вызовов - только в журнал, клиенту общее сообщение
    logger.error("Unhandled error: %s", exc,
                 exc_info=(type(exc), exc, exc.__traceback__),
                 extra={"request_id": _request_id(request)})
    return _response(request, 500, "INTERNAL_ERROR", INTERNAL_MESSAGE)


async def _http_exception_handler(request: Request, exc: StarletteHTTPException):
    # ошибки самого фреймворка: неизвестный путь (404), неверный метод (405) и т.д.
    if exc.status_code >= 500:
        return await _unexpected_handler(request, exc)
    try:
        status = HTTPStatus(exc.status_code)
        code, phrase = status.name, status.phrase
    except ValueError:
        code, phrase = "HTTP_ERROR", "error"
    return _response(request, exc.status_code, code, str(exc.detail or phrase))


def register_error_handlers(app: FastAPI) -> None:
    for exc_type, status_code, code in _DOMAIN_ERRORS:
        app.add_exception_handler(exc_type, _domain_handler(status_code, code))
    app.add_exception_handler(RequestValidationError, _validation_handler)
    app.add_exception_handler(StarletteHTTPException, _http_exception_handler)
    app.add_exception_handler(Exception, _unexpected_handler)
