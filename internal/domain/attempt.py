from dataclasses import dataclass
from datetime import datetime

IN_PROGRESS = "in_progress"
FINISHED = "finished"
EXPIRED = "expired"


@dataclass
class Attempt:
    """Попытка прохождения теста (таблица attempts)."""
    test_id: int
    user_id: int
    started_at: datetime
    max_score: int
    status: str = IN_PROGRESS
    score: int = 0
    finished_at: datetime | None = None
    id: int | None = None
