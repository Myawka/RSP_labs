"""Общие правила проверки параметров запроса и пути."""
from typing import Annotated

from fastapi import Path, Query

MAX_ID = 2**63 - 1   # максимум BIGINT

IdPath = Annotated[int, Path(ge=1, le=MAX_ID)]           # идентификатор в пути
Limit = Annotated[int, Query(ge=1, le=100)]              # 1..100
Offset = Annotated[int, Query(ge=0, le=1_000_000_000)]   # не меньше 0
