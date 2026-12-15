from datetime import datetime, timezone

from internal.database.postgres import db


class HealthService:
    @staticmethod
    async def get_health_status() -> dict:
        """Глубокая проверка: быстрый запрос SELECT 1 к PostgreSQL через пул соединений."""
        db_up = await db.ping()
        state = "UP" if db_up else "DOWN"
        return {
            "status": state,
            "db": state,
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
