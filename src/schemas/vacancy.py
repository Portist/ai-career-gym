"""
Модуль Pydantic-схем для работы с данными целевых вакансий.

Определяет структуру данных (DTO) для сериализации и валидации
информации о вакансии в ответах API после ее первичной обработки,
структурирования с помощью LLM и сохранения в реляционную базу данных.
"""

from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, ConfigDict


class VacancyResponse(BaseModel):
    """
    Схема ответа, возвращаемая клиенту при успешном импорте и анализе вакансии.

    Attributes:
        id (UUID): Внутренний уникальный первичный ключ вакансии в базе данных.
        external_id (str): Внешний идентификатор вакансии (например, ID с платформы HH.ru)
                           или сгенерированный хэш.
        title (str): Распознанное и нормализованное название целевой должности.
        raw_requirements (str): Структурированный текст, содержащий бизнес-требования,
                                ожидаемые навыки и описание позиции.
        parsed_at (datetime): Метка времени добавления и финальной обработки вакансии в системе.
    """
    id: UUID
    external_id: str
    title: str
    raw_requirements: str
    parsed_at: datetime

    # Конфигурация, разрешающая Pydantic инициализировать модель напрямую из ORM-объектов SQLAlchemy
    model_config = ConfigDict(from_attributes=True)