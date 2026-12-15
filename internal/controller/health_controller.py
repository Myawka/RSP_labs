from fastapi import APIRouter
from fastapi.responses import JSONResponse

from internal.service.health_service import HealthService

# Публичный маршрут: токен не нужен (его вызывает и healthcheck Docker)
router = APIRouter(tags=["Health"])


@router.get("/api/v1/health")
@router.get("/health")          # прежний короткий путь из ЛР №5
async def health_check():
    result = await HealthService.get_health_status()
    # 200 при работающей БД, 503 при потере связи (Docker healthcheck фиксирует деградацию)
    status_code = 200 if result["db"] == "UP" else 503
    return JSONResponse(status_code=status_code, content=result)
