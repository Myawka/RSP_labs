import logging
import sys
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from internal.config.config import config, ConfigError
from internal.middleware.request_id import setup_logging

setup_logging()   # формат журнала с requestId в каждой строке

# Проверка переменных окружения: при ошибке приложение не запускается
try:
    config.validate()
except ConfigError as e:
    print(f"[CONFIG] {e}", file=sys.stderr)
    sys.exit(1)
logging.getLogger("CONFIG").info("Environment variables loaded successfully")

from internal.database.postgres import db
from internal.repository.postgres import (
    PgUserRepo, PgQuizRepo, PgQuestionRepo, PgAttemptRepo,
)
from internal.controller.setup import configure_web


@asynccontextmanager
async def lifespan(app: FastAPI):
    await db.connect()   # пул + повторные попытки; при неудаче приложение не стартует

    # Репозитории создаются один раз на общем пуле соединений.
    # Сервисы собираются из них в internal/controller/dependencies.py
    app.state.user_repo = PgUserRepo(db.pool)
    app.state.quiz_repo = PgQuizRepo(db.pool)
    app.state.question_repo = PgQuestionRepo(db.pool)
    app.state.attempt_repo = PgAttemptRepo(db.pool)

    yield
    await db.close()


app = FastAPI(
    title=config.APP_NAME,
    version=config.VERSION,
    description="API для онлайн-платформы тестирования",
    lifespan=lifespan,
)

# промежуточное ПО (X-Request-ID), единый обработчик ошибок и маршруты
configure_web(app)

if __name__ == "__main__":
    uvicorn.run("my_cmd.app.main:app", host="0.0.0.0", port=config.HTTP_PORT, reload=True)
