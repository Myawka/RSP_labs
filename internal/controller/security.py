"""Аутентификация и авторизация в HTTP-слое.
get_actor      - проверяет заголовок Authorization: Bearer <token>, подпись и срок действия;
                 кладёт пользователя (userId, role) в контекст запроса (request.state.actor);
require_roles  - проверка роли (RBAC): нет нужной роли -> 403.
Ошибки выбрасываются как доменные и превращаются в ответы единым обработчиком."""
from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from internal.domain import Actor, ForbiddenError, UnauthorizedError

if TYPE_CHECKING:
    from internal.security.tokens import TokenService

# auto_error=False: ошибку формируем сами (единый формат), а Swagger получает кнопку Authorize
bearer_scheme = HTTPBearer(auto_error=False, description="JWT из POST /api/v1/auth/login")


def get_token_service(request: Request) -> "TokenService":
    return request.app.state.token_service


async def get_actor(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    tokens: "TokenService" = Depends(get_token_service),
) -> Actor:
    if credentials is None:                       # нет заголовка или схема не Bearer
        raise UnauthorizedError("authentication required")
    actor = tokens.parse(credentials.credentials)  # UnauthorizedError при плохом токене
    request.state.actor = actor
    return actor


def require_roles(*roles: str):
    async def dependency(actor: Actor = Depends(get_actor)) -> Actor:
        if actor.role not in roles:
            raise ForbiddenError("insufficient permissions")
        return actor
    return dependency
