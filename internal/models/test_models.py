from datetime import datetime
from typing import Annotated, Optional

from pydantic import (
    BaseModel, ConfigDict, Field, StringConstraints, ValidationInfo, field_validator,
)

from internal.domain import Quiz

INT_MAX = 2_147_483_647        # максимум столбца INT в PostgreSQL
SECONDS_PER_QUESTION = 5       # связь двух полей: на один вопрос не меньше 5 секунд

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)]


class CreateTestRequest(BaseModel):
    # extra="forbid": неизвестные поля (например, "role") отклоняются
    model_config = ConfigDict(extra="forbid")

    title: Title                                            # 1..255, как VARCHAR(255) NOT NULL
    description: Optional[Description] = None
    # strict=True: "10" (строка) и true не принимаются как числа
    questions_count: int = Field(strict=True, ge=1, le=INT_MAX)      # CHECK (questions_count > 0)
    time_limit_seconds: int = Field(strict=True, ge=1, le=INT_MAX)   # CHECK (time_limit_seconds > 0)

    @field_validator("time_limit_seconds")
    @classmethod
    def enough_time_for_questions(cls, value: int, info: ValidationInfo) -> int:
        # проверка связи двух полей (questions_count объявлено выше, поэтому уже проверено)
        count = info.data.get("questions_count")
        if count is not None and value < count * SECONDS_PER_QUESTION:
            raise ValueError(
                f"must allow at least {SECONDS_PER_QUESTION} seconds per question")
        return value


class UpdateTestRequest(CreateTestRequest):
    is_published: bool = Field(default=False, strict=True)


class TestResponse(BaseModel):
    id: int
    title: str
    description: Optional[str]
    author_id: int
    is_published: bool
    time_limit_seconds: int
    questions_count: int
    created_at: datetime

    @staticmethod
    def from_domain(q: Quiz) -> "TestResponse":
        return TestResponse(
            id=q.id, title=q.title, description=q.description,
            author_id=q.author_id, is_published=q.is_published,
            time_limit_seconds=q.time_limit_seconds,
            questions_count=q.questions_count, created_at=q.created_at,
        )
