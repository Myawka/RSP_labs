"""Внедрение зависимостей: здесь собираются сервисы из репозиториев и часов."""
from fastapi import Header, HTTPException, Request

from internal.service.attempt_service import AttemptService
from internal.service.clock import system_clock
from internal.service.quiz_service import QuizService


def get_quiz_service(request: Request) -> QuizService:
    return QuizService(request.app.state.quiz_repo)


def get_attempt_service(request: Request) -> AttemptService:
    s = request.app.state
    return AttemptService(s.attempt_repo, s.quiz_repo, s.user_repo, system_clock)


async def get_current_user_id(x_user_id: int | None = Header(default=None)) -> int:
    """ВРЕМЕННАЯ замена аутентификации: id пользователя берётся из заголовка X-User-Id.
    Когда появится реальный JWT, меняется только эта функция."""
    if x_user_id is None:
        raise HTTPException(status_code=401, detail="X-User-Id header is required")
    return x_user_id
