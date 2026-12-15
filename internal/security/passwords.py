"""Хэширование паролей: argon2id с автоматической солью.
Пароль нигде не сохраняется и не логируется, в базу попадает только хэш."""
from argon2 import PasswordHasher as _Argon2
from argon2.exceptions import InvalidHashError, VerificationError


class PasswordHasher:
    def __init__(self) -> None:
        self._argon2 = _Argon2()
        # Хэш-пустышка: при входе с несуществующим email проверка выполняется так же долго,
        # как с существующим, и по времени ответа нельзя угадать, есть ли такой email.
        self.dummy_hash: str = self._argon2.hash("dummy-password-for-timing")

    def hash(self, password: str) -> str:
        return self._argon2.hash(password)  # соль генерируется автоматически

    def verify(self, password: str, password_hash: str) -> bool:
        try:
            return bool(self._argon2.verify(password_hash, password))
        except (VerificationError, InvalidHashError):
            return False
