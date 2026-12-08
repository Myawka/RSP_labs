"""Внедрение зависимостей: здесь собираются сервисы из репозиториев и часов."""
from typing import Annotated

from fastapi import Header, Request

from internal.controller.params import MAX_ID
from internal.service.attempt_service import AttemptService
from internal.service.clock import system_clock
from internal.service.quiz_service import QuizService


def get_quiz_service(request: Request) -> QuizService:
    return QuizService(request.app.state.quiz_repo)


def get_attempt_service(request: Request) -> AttemptService:
    s = request.app.state
    return AttemptService(s.attempt_repo, s.quiz_repo, s.user_repo, system_clock)


async def get_current_user_id(
    x_user_id: Annotated[int, Header(ge=1, le=MAX_ID)],
) -> int:
    """ВРЕМЕННАЯ замена аутентификации: id пользователя берётся из заголовка X-User-Id.
    Отсутствующий или неверный заголовок даёт 400 VALIDATION_ERROR.
    Когда появится реальный JWT, меняется только эта функция (и ответ станет 401)."""
    return x_user_id
