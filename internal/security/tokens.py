"""JWT: выпуск и проверка токенов (HS256). Секрет берётся из переменной окружения JWT_SECRET."""
from datetime import datetime
from typing import Callable

import jwt

from internal.domain import Actor, ROLES, UnauthorizedError
from internal.service.clock import Clock, system_clock


class TokenService:
    ALGORITHM = "HS256"

    def __init__(self, secret: str, ttl_seconds: int, clock: Clock = system_clock) -> None:
        self._secret = secret
        self._ttl = ttl_seconds
        self._clock = clock

    def issue(self, user_id: int, role: str) -> tuple[str, int]:
        """Возвращает (токен, срок жизни в секундах). В payload только sub, role, iat, exp."""
        iat = int(self._clock().timestamp())
        payload = {"sub": str(user_id), "role": role, "iat": iat, "exp": iat + self._ttl}
        return jwt.encode(payload, self._secret, algorithm=self.ALGORITHM), self._ttl

    def parse(self, token: str) -> Actor:
        """Проверяет подпись и срок действия. Любая проблема -> UnauthorizedError."""
        try:
            claims = jwt.decode(
                token, self._secret,
                algorithms=[self.ALGORITHM],   # алгоритм задаём сами, из токена не берём
                options={"require": ["exp", "iat", "sub", "role"]},
            )
            role = str(claims["role"])
            if role not in ROLES:
                raise ValueError("unknown role")
            return Actor(user_id=int(claims["sub"]), role=role)
        except (jwt.PyJWTError, ValueError, KeyError):
            raise UnauthorizedError("invalid or expired token") from None
