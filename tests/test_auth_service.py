"""Модульные тесты AuthService: хэшер и выдача токенов заменены заглушками."""
import pytest

from internal.domain import ConflictError, UnauthorizedError, ROLE_EXAMINEE
from internal.service.auth_service import AuthService, INVALID_CREDENTIALS

from fakes import FakeUserRepo


class FakeHasher:
    """Не настоящее хэширование: только чтобы проверять логику сервиса."""
    dummy_hash = "hash:dummy"

    def hash(self, password: str) -> str:
        return "hash:" + password

    def verify(self, password: str, password_hash: str) -> bool:
        return password_hash == "hash:" + password


class FakeTokens:
    def issue(self, user_id: int, role: str):
        return f"token-{user_id}-{role}", 3600


def make_service():
    users = FakeUserRepo()
    return AuthService(users, FakeHasher(), FakeTokens()), users


async def test_register_stores_hash_and_default_role():
    service, users = make_service()
    user = await service.register("ivan", "Ivan@Example.COM", "secret123")

    assert user.id is not None
    assert user.email == "ivan@example.com"          # email приводится к нижнему регистру
    assert user.role == ROLE_EXAMINEE
    assert user.password_hash == "hash:secret123"    # в базу идёт хэш...
    assert "secret123" not in repr(user)             # ...а пароль не попадает даже в repr


async def test_register_duplicate_email_conflicts():
    service, _ = make_service()
    await service.register("ivan", "ivan@example.com", "secret123")

    with pytest.raises(ConflictError):
        await service.register("other", "IVAN@example.com", "another123")  # регистр не важен


async def test_login_success_returns_token_with_role():
    service, _ = make_service()
    user = await service.register("ivan", "ivan@example.com", "secret123")

    result = await service.login("ivan@example.com", "secret123")

    assert result.access_token == f"token-{user.id}-{ROLE_EXAMINEE}"
    assert result.expires_in == 3600


async def test_login_errors_are_indistinguishable():
    service, _ = make_service()
    await service.register("ivan", "ivan@example.com", "secret123")

    with pytest.raises(UnauthorizedError) as wrong_password:
        await service.login("ivan@example.com", "wrong-password")
    with pytest.raises(UnauthorizedError) as unknown_email:
        await service.login("nobody@example.com", "secret123")

    # одно и то же сообщение: нельзя узнать, существует ли такой email
    assert str(wrong_password.value) == str(unknown_email.value) == INVALID_CREDENTIALS
