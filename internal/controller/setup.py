"""Сборка веб-слоя: промежуточное ПО, обработчик ошибок, маршруты.
Используется и приложением, и HTTP-тестами (без БД)."""
from fastapi import FastAPI

from internal.controller import (
    health_controller, auth_controller, test_controller, attempt_controller,
)
from internal.controller.error_handlers import register_error_handlers
from internal.middleware.access_log import AccessLogMiddleware
from internal.middleware.request_id import RequestIdMiddleware


def configure_web(app: FastAPI) -> None:
    # Каждый следующий add_middleware становится ВНЕШНИМ слоем. Порядок выполнения запроса:
    # RequestIdMiddleware -> AccessLogMiddleware -> обработчик ошибок -> маршрут
    app.add_middleware(AccessLogMiddleware)
    app.add_middleware(RequestIdMiddleware)
    register_error_handlers(app)
    app.include_router(health_controller.router)
    app.include_router(auth_controller.router)
    app.include_router(test_controller.router)
    app.include_router(attempt_controller.router)
