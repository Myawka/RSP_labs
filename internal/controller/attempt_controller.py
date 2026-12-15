from fastapi import APIRouter, Depends, Response, status

from internal.controller.dependencies import get_attempt_service
from internal.controller.params import IdPath
from internal.controller.security import get_actor
from internal.domain import Actor
from internal.models.attempt_models import AttemptResponse
from internal.service.attempt_service import AttemptService

# Весь роутер требует токен; владение попыткой проверяет сервис (403 для чужой попытки)
router = APIRouter(prefix="/api/v1", tags=["Attempts"], dependencies=[Depends(get_actor)])


@router.post("/tests/{test_id}/attempts", response_model=AttemptResponse,
             status_code=status.HTTP_201_CREATED)
async def start_attempt(
    test_id: IdPath,
    response: Response,
    actor: Actor = Depends(get_actor),
    service: AttemptService = Depends(get_attempt_service),
):
    attempt = await service.start(actor.user_id, test_id)
    response.headers["Location"] = f"/api/v1/attempts/{attempt.id}"
    return AttemptResponse.from_domain(attempt)


@router.get("/attempts/{attempt_id}", response_model=AttemptResponse)
async def get_attempt(attempt_id: IdPath,
                      actor: Actor = Depends(get_actor),
                      service: AttemptService = Depends(get_attempt_service)):
    return AttemptResponse.from_domain(await service.get(attempt_id, actor))


@router.post("/attempts/{attempt_id}/finish", response_model=AttemptResponse)
async def finish_attempt(attempt_id: IdPath,
                         actor: Actor = Depends(get_actor),
                         service: AttemptService = Depends(get_attempt_service)):
    return AttemptResponse.from_domain(await service.finish(attempt_id, actor))
