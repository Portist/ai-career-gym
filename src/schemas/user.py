"""
Модуль Pydantic-схем для профилей пользователей.

Определяет структуры данных (DTO) для строгой валидации входящих запросов
при регистрации новых кандидатов и сериализации данных пользователя
в формат JSON для исходящих ответов API.
"""

from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, ConfigDict


class UserCreate(BaseModel):
    """
    Схема запроса (DTO) для регистрации нового пользователя в системе.

    Attributes:
        tg_id (int): Уникальный числовой идентификатор пользователя в мессенджере Telegram.
        username (str | None): Опциональное имя пользователя (username) в мессенджере.
    """
    tg_id: int
    username: str | None = None


class UserResponse(BaseModel):
    """
    Схема ответа, содержащая публичные данные профиля пользователя.

    Attributes:
        id (UUID): Внутренний уникальный первичный ключ пользователя в базе данных.
        tg_id (int): Внешний идентификатор пользователя в мессенджере Telegram.
        username (str | None): Имя пользователя (username), если оно было предоставлено.
        created_at (datetime): Метка времени регистрации пользователя в системе.
    """
    id: UUID
    tg_id: int
    username: str | None
    created_at: datetime

    # Конфигурация, разрешающая Pydantic инициализировать модель напрямую из ORM-объектов SQLAlchemy
    model_config = ConfigDict(from_attributes=True)