"""
Модуль Pydantic-схем для работы с данными резюме.
Определяет структуры данных для валидации и сериализации ответов API.
"""

from pydantic import BaseModel, ConfigDict
from uuid import UUID
from datetime import datetime


class CVResponse(BaseModel):
    """
    Схема ответа, возвращаемая при успешной загрузке и сохранении резюме.

    Атрибуты:
        id (UUID): Внутренний уникальный идентификатор документа.
        user_id (UUID): Идентификатор пользователя, загрузившего резюме.
        title (str): Название загруженного файла.
        s3_key (str): Относительный путь (ключ) к файлу в объектном хранилище.
        is_active (bool): Флаг, указывающий, используется ли данное резюме по умолчанию.
        created_at (datetime): Временная метка добавления документа в систему.
    """
    id: UUID
    user_id: UUID
    title: str
    s3_key: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)