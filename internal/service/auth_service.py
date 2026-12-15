"""Сервис регистрации и входа. Про HTTP ничего не знает; хэширование и JWT получает извне."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Protocol

from internal.domain import (
    User, ROLE_EXAMINEE, NotFoundError, ConflictError, UnauthorizedError,
)
from internal.repository.interfaces import UserRepository


class PasswordHasherPort(Protocol):
    dummy_hash: str
    def hash(self, password: str) -> str: ...
    def verify(self, password: str, password_hash: str) -> bool: ...


class TokenIssuerPort(Protocol):
    def issue(self, user_id: int, role: str) -> tuple[str, int]: ...


@dataclass
class AuthResult:
    access_token: str
    expires_in: int


INVALID_CREDENTIALS = "invalid email or password"   # одно сообщение для любой ошибки входа


class AuthService:
    def __init__(self, users: UserRepository, hasher: PasswordHasherPort,
                 tokens: TokenIssuerPort) -> None:
        self._users = users
        self._hasher = hasher
        self._tokens = tokens

    async def register(self, username: str, email: str, password: str) -> User:
        email = email.strip().lower()   # email без учёта регистра

        try:
            await self._users.get_by_email(email)
        except NotFoundError:
            pass
        else:
            raise ConflictError("email is already registered")

        # хэширование загружает процессор, поэтому выполняется вне цикла событий
        password_hash = await asyncio.to_thread(self._hasher.hash, password)
        user = User(email=email, username=username.strip(),
                    password_hash=password_hash, role=ROLE_EXAMINEE)
        # гонка двух регистраций одного email закрывается UNIQUE в БД (AlreadyExistsError -> 409)
        await self._users.create(user)
        return user

    async def login(self, email: str, password: str) -> AuthResult:
        email = email.strip().lower()
        try:
            user: User | None = await self._users.get_by_email(email)
        except NotFoundError:
            user = None

        # проверка выполняется всегда (с хэшем-пустышкой, если пользователя нет)
        stored_hash = user.password_hash if user else self._hasher.dummy_hash
        password_ok = await asyncio.to_thread(self._hasher.verify, password, stored_hash)

        if user is None or not password_ok:
            raise UnauthorizedError(INVALID_CREDENTIALS)   # не раскрываем, что именно неверно

        token, expires_in = self._tokens.issue(user.id, user.role)
        return AuthResult(access_token=token, expires_in=expires_in)
