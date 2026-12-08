"""Преобразование списка ошибок валидации (формат Pydantic) в код ошибки API и details.
Чистые функции: их можно тестировать без веб-сервера."""
from __future__ import annotations

_LOC_PREFIXES = {"body", "query", "path", "header", "cookie"}

# Ошибки разбора тела запроса: неверный синтаксис JSON, неизвестное поле, неверный тип значения
MALFORMED_TYPES = {
    "json_invalid", "extra_forbidden",
    "int_type", "int_parsing", "int_from_float",
    "float_type", "float_parsing",
    "string_type", "bool_type", "bool_parsing",
    "dict_type", "list_type", "model_type", "model_attributes_type",
}

VALIDATION_MESSAGE = "request validation failed"
MALFORMED_MESSAGE = "request body is not valid JSON for this operation"


def field_name(loc) -> str | None:
    """Имя поля из пути ошибки: ('body', 'title') -> 'title'."""
    parts = [p for p in loc if isinstance(p, str) and p not in _LOC_PREFIXES]
    return ".".join(parts) or None


def issue_text(err: dict) -> str:
    t = err.get("type", "")
    if t == "extra_forbidden":
        return "unknown field"
    if t in MALFORMED_TYPES:
        return "invalid value"
    return str(err.get("msg", "invalid value")).removeprefix("Value error, ")


def classify(errors: list[dict]) -> tuple[str, str, list[dict]]:
    """Возвращает (code, message, details)."""
    malformed = any(
        e.get("loc") and e["loc"][0] == "body" and e.get("type") in MALFORMED_TYPES
        for e in errors
    )
    details = []
    for e in errors:
        field = field_name(e.get("loc", ()))
        if field is not None:
            details.append({"field": field, "issue": issue_text(e)})
    if malformed:
        return "MALFORMED_JSON", MALFORMED_MESSAGE, details
    return "VALIDATION_ERROR", VALIDATION_MESSAGE, details
