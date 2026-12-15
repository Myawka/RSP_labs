"""Модульные тесты журнала запросов: чистый ASGI, без веб-фреймворка и БД."""
import json
import logging

import pytest

from internal.domain import Actor, ROLE_EXAMINEE
from internal.middleware.access_log import AccessLogMiddleware


class ListHandler(logging.Handler):
    def __init__(self):
        super().__init__()
        self.lines: list[str] = []

    def emit(self, record):
        self.lines.append(record.getMessage())


@pytest.fixture
def access_lines():
    logger = logging.getLogger("ACCESS")
    handler = ListHandler()
    logger.addHandler(handler)
    old_level = logger.level
    logger.setLevel(logging.INFO)
    yield handler.lines
    logger.removeHandler(handler)
    logger.setLevel(old_level)


def make_scope(path="/api/v1/tests", method="GET", state=None, query=b"token=super-secret"):
    return {
        "type": "http", "method": method, "path": path, "query_string": query,
        "headers": [(b"authorization", b"Bearer very.secret.jwt")],
        "state": state if state is not None else {},
    }


async def call(app, scope):
    sent = []

    async def receive():
        return {"type": "http.request", "body": b"password=secret123", "more_body": False}

    async def send(message):
        sent.append(message)

    await AccessLogMiddleware(app)(scope, receive, send)
    return sent


def responder(status: int):
    async def app(scope, receive, send):
        await send({"type": "http.response.start", "status": status, "headers": []})
        await send({"type": "http.response.body", "body": b""})
    return app


async def test_logs_request_id_method_path_status_latency_and_user(access_lines):
    scope = make_scope(state={"request_id": "req-123", "actor": Actor(5, ROLE_EXAMINEE)})
    await call(responder(200), scope)

    assert len(access_lines) == 1
    entry = json.loads(access_lines[0])
    assert entry["requestId"] == "req-123"
    assert entry["method"] == "GET"
    assert entry["path"] == "/api/v1/tests"
    assert entry["status"] == 200
    assert entry["userId"] == 5
    assert isinstance(entry["latency_ms"], (int, float)) and entry["latency_ms"] >= 0


async def test_secrets_never_reach_the_log(access_lines):
    await call(responder(200), make_scope(state={"request_id": "r1"}))

    text = " ".join(access_lines)
    for secret in ("very.secret.jwt", "Bearer", "authorization", "super-secret", "secret123", "token="):
        assert secret.lower() not in text.lower()


async def test_anonymous_request_has_no_user(access_lines):
    await call(responder(401), make_scope(state={"request_id": "r2"}))

    entry = json.loads(access_lines[0])
    assert entry["status"] == 401
    assert entry["userId"] is None


async def test_crash_is_logged_as_500_and_still_raised(access_lines):
    async def broken(scope, receive, send):
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        await call(broken, make_scope(state={"request_id": "r3"}))

    entry = json.loads(access_lines[0])
    assert entry["status"] == 500 and entry["level"] == "ERROR"
