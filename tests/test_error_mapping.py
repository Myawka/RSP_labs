"""Тесты разбора ошибок валидации: чистые функции, без веб-сервера и БД."""
from internal.controller.validation_errors import classify, field_name


def err(type_, loc, msg="msg"):
    return {"type": type_, "loc": loc, "msg": msg}


def test_range_errors_are_validation_error_with_all_fields():
    code, message, details = classify([
        err("string_too_short", ("body", "title"), "String should have at least 1 character"),
        err("greater_than_equal", ("body", "time_limit_seconds"), "Input should be greater than or equal to 1"),
    ])
    assert code == "VALIDATION_ERROR"
    assert message == "request validation failed"
    assert [d["field"] for d in details] == ["title", "time_limit_seconds"]


def test_unknown_field_is_malformed_json():
    code, _, details = classify([err("extra_forbidden", ("body", "role"))])
    assert code == "MALFORMED_JSON"
    assert details == [{"field": "role", "issue": "unknown field"}]


def test_broken_json_is_malformed_json_without_details():
    code, _, details = classify([err("json_invalid", ("body", 9), "JSON decode error")])
    assert code == "MALFORMED_JSON"
    assert details == []


def test_wrong_type_in_body_is_malformed_json():
    code, _, details = classify([err("int_type", ("body", "questions_count"))])
    assert code == "MALFORMED_JSON"
    assert details == [{"field": "questions_count", "issue": "invalid value"}]


def test_wrong_type_in_path_is_validation_error():
    code, _, details = classify([err("int_parsing", ("path", "test_id"))])
    assert code == "VALIDATION_ERROR"
    assert details[0]["field"] == "test_id"


def test_custom_validator_prefix_removed():
    _, _, details = classify([err("value_error", ("body", "time_limit_seconds"),
                                  "Value error, must allow at least 5 seconds per question")])
    assert details[0]["issue"] == "must allow at least 5 seconds per question"


def test_field_name_skips_location_prefix():
    assert field_name(("query", "limit")) == "limit"
    assert field_name(("body", 12)) is None
