"""Внедрение зависимостей: здесь собираются сервисы из репозиториев, хэшера, токенов и часов."""
from fastapi import Request

from internal.service.attempt_service import AttemptService
from internal.service.auth_service import AuthService
from internal.service.clock import system_clock
from internal.service.quiz_service import QuizService


def get_quiz_service(request: Request) -> QuizService:
    return QuizService(request.app.state.quiz_repo)


def get_attempt_service(request: Request) -> AttemptService:
    s = request.app.state
    return AttemptService(s.attempt_repo, s.quiz_repo, s.user_repo, system_clock)


def get_auth_service(request: Request) -> AuthService:
    s = request.app.state
    return AuthService(s.user_repo, s.password_hasher, s.token_service)
