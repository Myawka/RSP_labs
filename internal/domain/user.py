from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class User:
    email: str
    username: str
    # repr=False: хеш пароля не попадает в логи и отладочный вывод
    password_hash: str = field(repr=False)
    role: str = "examinee"
    id: int | None = None              # заполняется БД при Create
    created_at: datetime | None = None  # заполняется БД при Create

    def to_public_dict(self) -> dict:
        """Данные для ответа клиенту: БЕЗ password_hash."""
        return {
            "id": self.id,
            "email": self.email,
            "username": self.username,
            "role": self.role,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
