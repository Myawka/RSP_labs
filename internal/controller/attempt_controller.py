from fastapi import APIRouter, Depends, Response, status

from internal.controller.dependencies import get_attempt_service, get_current_user_id
from internal.controller.params import IdPath
from internal.models.attempt_models import AttemptResponse
from internal.service.attempt_service import AttemptService

router = APIRouter(prefix="/api/v1", tags=["Attempts"])


@router.post("/tests/{test_id}/attempts", response_model=AttemptResponse,
             status_code=status.HTTP_201_CREATED)
async def start_attempt(
    test_id: IdPath,
    response: Response,
    user_id: int = Depends(get_current_user_id),
    service: AttemptService = Depends(get_attempt_service),
):
    attempt = await service.start(user_id, test_id)
    response.headers["Location"] = f"/api/v1/attempts/{attempt.id}"
    return AttemptResponse.from_domain(attempt)


@router.get("/attempts/{attempt_id}", response_model=AttemptResponse)
async def get_attempt(attempt_id: IdPath,
                      service: AttemptService = Depends(get_attempt_service)):
    return AttemptResponse.from_domain(await service.get(attempt_id))


@router.post("/attempts/{attempt_id}/finish", response_model=AttemptResponse)
async def finish_attempt(attempt_id: IdPath,
                         service: AttemptService = Depends(get_attempt_service)):
    return AttemptResponse.from_domain(await service.finish(attempt_id))
