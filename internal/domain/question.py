from dataclasses import dataclass
from datetime import datetime


@dataclass
class Question:
    """Вопрос из банка вопросов (таблица questions)."""
    author_id: int
    question_text: str
    question_type: str = "single"
    id: int | None = None
    created_at: datetime | None = None
