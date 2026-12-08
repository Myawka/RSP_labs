from datetime import datetime
from typing import Optional

from pydantic import BaseModel

from internal.domain import Quiz


class CreateTestRequest(BaseModel):
    title: str
    description: Optional[str] = None
    time_limit_seconds: int
    questions_count: int


class UpdateTestRequest(CreateTestRequest):
    is_published: bool = False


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
