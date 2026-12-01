from dataclasses import dataclass
from datetime import datetime


@dataclass
class Quiz:
    """Тест (таблица tests)."""
    author_id: int
    title: str
    time_limit_seconds: int
    questions_count: int
    description: str | None = None
    is_published: bool = False
    id: int | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
