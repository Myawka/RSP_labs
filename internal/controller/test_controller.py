from fastapi import APIRouter, Depends, Response, status

from internal.controller.dependencies import get_quiz_service
from internal.controller.params import IdPath, Limit, Offset
from internal.controller.security import get_actor, require_roles
from internal.domain import Actor, ROLE_AUTHOR
from internal.models.test_models import CreateTestRequest, UpdateTestRequest, TestResponse
from internal.service.quiz_service import QuizService

# Весь роутер требует токен (401 без него); управление тестами - только роль author (403 иначе)
router = APIRouter(prefix="/api/v1/tests", tags=["Tests"], dependencies=[Depends(get_actor)])

require_author = require_roles(ROLE_AUTHOR)


@router.post("", response_model=TestResponse, status_code=status.HTTP_201_CREATED)
async def create_test(
    req: CreateTestRequest,
    response: Response,
    actor: Actor = Depends(require_author),
    service: QuizService = Depends(get_quiz_service),
):
    quiz = await service.create(actor.user_id, req.title, req.description,
                                req.time_limit_seconds, req.questions_count)
    response.headers["Location"] = f"/api/v1/tests/{quiz.id}"
    return TestResponse.from_domain(quiz)


@router.get("", response_model=list[TestResponse])
async def list_tests(limit: Limit = 20, offset: Offset = 0,
                     is_published: bool | None = None,
                     service: QuizService = Depends(get_quiz_service)):
    quizzes = await service.list(limit, offset, is_published)
    return [TestResponse.from_domain(q) for q in quizzes]


@router.get("/{test_id}", response_model=TestResponse)
async def get_test(test_id: IdPath, service: QuizService = Depends(get_quiz_service)):
    return TestResponse.from_domain(await service.get(test_id))


@router.put("/{test_id}", response_model=TestResponse,
            dependencies=[Depends(require_author)])
async def update_test(test_id: IdPath, req: UpdateTestRequest,
                      service: QuizService = Depends(get_quiz_service)):
    quiz = await service.update(test_id, req.title, req.description,
                                req.time_limit_seconds, req.questions_count,
                                req.is_published)
    return TestResponse.from_domain(quiz)


@router.delete("/{test_id}", status_code=status.HTTP_204_NO_CONTENT,
               dependencies=[Depends(require_author)])
async def delete_test(test_id: IdPath, service: QuizService = Depends(get_quiz_service)):
    await service.delete(test_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
