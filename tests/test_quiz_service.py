"""Модульные тесты QuizService: без БД и без веб-сервера."""
import pytest

from internal.domain import InvalidInputError, NotFoundError
from internal.service.quiz_service import QuizService

from fakes import FakeQuizRepo


async def test_create_saves_trimmed_title_and_defaults():
    repo = FakeQuizRepo()
    quiz = await QuizService(repo).create(1, "  Python  ", None, 600, 5)

    assert quiz.id is not None
    assert quiz.title == "Python"           # пробелы по краям убраны
    assert quiz.time_limit_seconds == 600
    assert quiz.is_published is False       # новый тест не опубликован


@pytest.mark.parametrize("title, seconds, count", [
    ("   ", 600, 5),         # пустое название
    ("Python", 0, 5),        # время меньше минуты
    ("Python", 100_000, 5),  # время больше 8 часов
    ("Python", 600, 0),      # нет вопросов
])
async def test_create_rejects_invalid_input(title, seconds, count):
    repo = FakeQuizRepo()
    with pytest.raises(InvalidInputError):
        await QuizService(repo).create(1, title, None, seconds, count)
    assert repo.items == {}                 # в репозиторий ничего не попало


async def test_list_clamps_limit_and_filters_published():
    repo = FakeQuizRepo()
    service = QuizService(repo)
    for i in range(3):
        await service.create(1, f"Quiz {i}", None, 600, 5)
    first = await service.get(1)
    await service.update(first.id, first.title, None, 600, 5, True)  # опубликован

    assert len(await service.list(limit=2, offset=0)) == 2
    assert len(await service.list(limit=-5, offset=0)) == 1          # limit < 1 -> 1
    published = await service.list(limit=20, offset=0, is_published=True)
    assert [q.id for q in published] == [first.id]


async def test_update_missing_quiz_raises_not_found():
    with pytest.raises(NotFoundError):
        await QuizService(FakeQuizRepo()).update(999, "T", None, 600, 5, True)
