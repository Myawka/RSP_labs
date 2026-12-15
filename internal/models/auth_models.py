from datetime import datetime
from typing import Annotated, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, StringConstraints

from internal.domain import User


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=50)]
    email: EmailStr
    # не менее 8 символов; верхняя граница защищает от слишком дорогого хэширования
    password: Annotated[str, StringConstraints(min_length=8, max_length=128)]


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class UserResponse(BaseModel):
    """В ответе НЕТ password и password_hash."""
    id: int
    username: str
    email: str
    role: str
    created_at: Optional[datetime] = None

    @staticmethod
    def from_domain(u: User) -> "UserResponse":
        return UserResponse(id=u.id, username=u.username, email=u.email,
                            role=u.role, created_at=u.created_at)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    expires_in: int
