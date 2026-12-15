"""Проверка, что openapi.yaml описывает ровно те эндпоинты, которые есть в коде,
и что сам файл корректен как OpenAPI-документ."""
import re
from pathlib import Path

import pytest
import yaml
from fastapi import FastAPI
from fastapi.routing import APIRoute

from internal.controller.setup import configure_web

SPEC_PATH = Path(__file__).resolve().parent.parent / "openapi.yaml"
PREFIX = "/api/v1"          # servers.url в спецификации
HTTP_METHODS = {"get", "post", "put", "delete", "patch"}


def normalize(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "{}", path)    # {testId} и {test_id} считаются одним и тем же


def spec_operations() -> set[tuple[str, str]]:
    spec = yaml.safe_load(SPEC_PATH.read_text(encoding="utf-8"))
    return {(m.upper(), normalize(path))
            for path, ops in spec["paths"].items()
            for m in ops if m in HTTP_METHODS}


def code_operations() -> set[tuple[str, str]]:
    app = FastAPI()
    configure_web(app)
    result = set()
    for route in app.routes:
        if isinstance(route, APIRoute) and route.path.startswith(PREFIX + "/"):
            for method in route.methods:
                result.add((method, normalize(route.path[len(PREFIX):])))
    return result


def test_spec_describes_exactly_the_implemented_endpoints():
    spec_ops, code_ops = spec_operations(), code_operations()

    assert code_ops - spec_ops == set(), "в коде есть эндпоинты, которых нет в openapi.yaml"
    assert spec_ops - code_ops == set(), "в openapi.yaml есть эндпоинты, которых нет в коде"


def test_spec_is_a_valid_openapi_document():
    validator = pytest.importorskip("openapi_spec_validator")
    spec = yaml.safe_load(SPEC_PATH.read_text(encoding="utf-8"))
    validator.validate(spec)        # бросает исключение при ошибках


def test_spec_declares_bearer_auth_and_error_schema():
    spec = yaml.safe_load(SPEC_PATH.read_text(encoding="utf-8"))
    assert spec["components"]["securitySchemes"]["bearerAuth"]["scheme"] == "bearer"
    codes = spec["components"]["schemas"]["Error"]["properties"]["error"]["properties"]["code"]["enum"]
    assert {"VALIDATION_ERROR", "MALFORMED_JSON", "INVALID_INPUT", "UNAUTHORIZED",
            "FORBIDDEN", "NOT_FOUND", "CONFLICT", "INTERNAL_ERROR"} <= set(codes)
