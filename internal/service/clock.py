"""Источник времени. Передаётся в сервис как зависимость, чтобы в тестах
время можно было «заморозить»."""
from datetime import datetime, timezone
from typing import Callable

Clock = Callable[[], datetime]


def system_clock() -> datetime:
    return datetime.now(timezone.utc)
