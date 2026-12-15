from dataclasses import dataclass

# Роли из схемы БД (CHECK на users.role). Соответствие ролям из задания ЛР №9:
#   examinee (Тестируемый)      ~ роль "user"
#   author   (Составитель тестов) ~ роль "admin": управляет тестами и видит чужие результаты
ROLE_EXAMINEE = "examinee"
ROLE_AUTHOR = "author"
ROLES = (ROLE_EXAMINEE, ROLE_AUTHOR)


@dataclass(frozen=True)
class Actor:
    """Кто выполняет действие: данные из проверенного JWT (передаются в сервисы)."""
    user_id: int
    role: str

    @property
    def is_author(self) -> bool:
        return self.role == ROLE_AUTHOR
