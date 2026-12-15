class DomainError(Exception):
    """Базовый класс доменных ошибок (не зависит ни от драйвера БД, ни от HTTP)."""


class NotFoundError(DomainError):
    """Запись не найдена."""


class AlreadyExistsError(DomainError):
    """Нарушение уникальности (например, email уже занят)."""


class ConflictError(DomainError):
    """Нарушение связей: запись используется другими данными."""


class InvalidInputError(DomainError):
    """Нарушение CHECK или неверный формат значения."""


class UnauthorizedError(DomainError):
    """Не удалось установить личность: неверный пароль, нет или плохой токен."""


class ForbiddenError(DomainError):
    """Личность известна, но прав на это действие нет."""
