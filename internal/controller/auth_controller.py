from fastapi import APIRouter, Depends, status

from internal.controller.dependencies import get_auth_service
from internal.models.auth_models import (
    LoginRequest, RegisterRequest, TokenResponse, UserResponse,
)
from internal.service.auth_service import AuthService

# Публичные маршруты: токен не нужен
router = APIRouter(prefix="/api/v1/auth", tags=["Auth"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(req: RegisterRequest, service: AuthService = Depends(get_auth_service)):
    user = await service.register(req.username, req.email, req.password)
    return UserResponse.from_domain(user)


@router.post("/login", response_model=TokenResponse)
async def login(req: LoginRequest, service: AuthService = Depends(get_auth_service)):
    result = await service.login(req.email, req.password)
    return TokenResponse(access_token=result.access_token, expires_in=result.expires_in)
