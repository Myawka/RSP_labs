from datetime import datetime
from typing import Optional

from pydantic import BaseModel

from internal.domain import Attempt


class AttemptResponse(BaseModel):
    """Используется и как AttemptResponse (старт), и как AttemptResultResponse (итог)."""
    id: int
    test_id: int
    user_id: int
    status: str
    started_at: datetime
    finished_at: Optional[datetime]
    score: int
    max_score: int

    @staticmethod
    def from_domain(a: Attempt) -> "AttemptResponse":
        return AttemptResponse(
            id=a.id, test_id=a.test_id, user_id=a.user_id, status=a.status,
            started_at=a.started_at, finished_at=a.finished_at,
            score=a.score, max_score=a.max_score,
        )
