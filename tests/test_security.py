"""Тесты хэширования паролей и JWT (используют библиотеки argon2-cffi и PyJWT)."""
import base64
import json
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from internal.domain import Actor, UnauthorizedError, ROLE_AUTHOR, ROLE_EXAMINEE
from internal.security.passwords import PasswordHasher
from internal.security.tokens import TokenService

SECRET = "unit-test-secret-0123456789abcdef-0123456789"


def b64(data: dict) -> str:
    raw = json.dumps(data).encode()
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


# --- пароли
def test_password_is_hashed_with_salt():
    hasher = PasswordHasher()
    first = hasher.hash("secret123")
    second = hasher.hash("secret123")

    assert first != "secret123"
    assert first != second            # соль разная: одинаковые пароли дают разные хэши
    assert hasher.verify("secret123", first) is True
    assert hasher.verify("wrong", first) is False


def test_verify_with_garbage_hash_is_false_not_error():
    hasher = PasswordHasher()
    assert hasher.verify("secret123", "hash") is False   # например, старая запись в БД
    assert hasher.verify("secret123", hasher.dummy_hash) is False


# --- токены
def test_token_roundtrip_keeps_user_id_and_role():
    tokens = TokenService(SECRET, 3600)
    token, expires_in = tokens.issue(5, ROLE_AUTHOR)

    assert expires_in == 3600
    assert tokens.parse(token) == Actor(user_id=5, role=ROLE_AUTHOR)
    claims = jwt.decode(token, SECRET, algorithms=["HS256"])
    assert set(claims) == {"sub", "role", "iat", "exp"}   # в payload нет секретных данных


def test_expired_token_is_rejected():
    past = datetime.now(timezone.utc) - timedelta(hours=2)
    token, _ = TokenService(SECRET, 3600, clock=lambda: past).issue(5, ROLE_EXAMINEE)

    with pytest.raises(UnauthorizedError):
        TokenService(SECRET, 3600).parse(token)


def test_token_signed_with_other_secret_is_rejected():
    token, _ = TokenService("another-secret-0123456789abcdef-0123456789", 3600).issue(5, ROLE_EXAMINEE)
    with pytest.raises(UnauthorizedError):
        TokenService(SECRET, 3600).parse(token)


def test_tampered_payload_is_rejected():
    token, _ = TokenService(SECRET, 3600).issue(5, ROLE_EXAMINEE)
    header, payload, signature = token.split(".")
    evil = b64({"sub": "5", "role": ROLE_AUTHOR, "iat": 1, "exp": 9999999999})

    with pytest.raises(UnauthorizedError):
        TokenService(SECRET, 3600).parse(f"{header}.{evil}.{signature}")


def test_alg_none_and_garbage_are_rejected():
    unsigned = f'{b64({"alg": "none", "typ": "JWT"})}.{b64({"sub": "1", "role": ROLE_AUTHOR, "iat": 1, "exp": 9999999999})}.'
    tokens = TokenService(SECRET, 3600)

    for bad in (unsigned, "invalid.token", "", "a.b.c"):
        with pytest.raises(UnauthorizedError):
            tokens.parse(bad)


def test_unknown_role_in_token_is_rejected():
    token = jwt.encode({"sub": "1", "role": "root", "iat": 1_700_000_000, "exp": 9_999_999_999},
                       SECRET, algorithm="HS256")
    with pytest.raises(UnauthorizedError):
        TokenService(SECRET, 3600).parse(token)
