"""Промежуточное ПО: присваивает каждому запросу уникальный идентификатор.
Идентификатор попадает в заголовок X-Request-ID, в тело ответа об ошибке
и в каждую строку журнала."""
import contextvars
import logging
import uuid

from starlette.datastructures import MutableHeaders

request_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")

LOG_FORMAT = "%(asctime)s %(levelname)s [%(name)s] [requestId=%(request_id)s] %(message)s"


class RequestIdFilter(logging.Filter):
    """Добавляет requestId в каждую запись журнала."""

    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "request_id"):   # extra={"request_id": ...} имеет приоритет
            record.request_id = request_id_var.get()
        return True


def setup_logging() -> None:
    logging.basicConfig(level=logging.INFO, format=LOG_FORMAT)
    f = RequestIdFilter()
    for handler in logging.getLogger().handlers:
        handler.addFilter(f)

    from internal.middleware.access_log import configure_access_logger
    configure_access_logger()   # JSON-журнал запросов (ЛР №10)


class RequestIdMiddleware:
    """Выполняется ДО обработчика (роутера): идентификатор уже есть, когда начинает работать код приложения."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = str(uuid.uuid4())
        scope.setdefault("state", {})["request_id"] = request_id   # доступен как request.state.request_id
        token = request_id_var.set(request_id)                      # доступен в журнале

        async def send_with_header(message):
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message)["X-Request-ID"] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_header)
        finally:
            request_id_var.reset(token)
