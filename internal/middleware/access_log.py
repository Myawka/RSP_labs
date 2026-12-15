"""Журнал HTTP-запросов: одна JSON-запись на каждый обработанный запрос.
В запись попадают только безопасные поля: requestId, метод, путь (без строки запроса),
код ответа, время выполнения и userId. Заголовки (Authorization), тела запросов и пароли
в журнал не пишутся вообще, поэтому утечь через него нечему."""
import json
import logging
import time
from datetime import datetime, timezone

logger = logging.getLogger("ACCESS")


def configure_access_logger() -> None:
    """Отдельный логгер, который выводит чистые JSON-строки (по одной на запрос)."""
    logger.setLevel(logging.INFO)
    logger.propagate = False          # не дублировать строки в общем журнале
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)


class AccessLogMiddleware:
    """Выполняется ПОСЛЕ RequestIdMiddleware (внутри него): идентификатор запроса уже есть."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = time.perf_counter()
        result = {"status": 500}   # если приложение упадёт до ответа, клиент получит 500

        async def send_and_remember_status(message):
            if message["type"] == "http.response.start":
                result["status"] = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_and_remember_status)
        finally:
            self._write(scope, result["status"], (time.perf_counter() - started) * 1000)

    @staticmethod
    def _write(scope, status: int, latency_ms: float) -> None:
        state = scope.get("state", {})
        actor = state.get("actor")   # кладётся при успешной проверке токена
        entry = {
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
            "level": "ERROR" if status >= 500 else "INFO",
            "event": "http_request",
            "requestId": state.get("request_id", "-"),
            "method": scope.get("method", "-"),
            "path": scope.get("path", "-"),          # без строки запроса: в ней бывают секреты
            "status": status,
            "latency_ms": round(latency_ms, 2),
            "userId": getattr(actor, "user_id", None),
        }
        message = json.dumps(entry, ensure_ascii=False)
        if status >= 500:
            logger.error(message)
        else:
            logger.info(message)
