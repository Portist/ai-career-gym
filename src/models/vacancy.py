"""
Модуль реляционной модели данных для целевых вакансий.

Определяет структуру таблицы `vacancies` для хранения извлеченных
требований работодателей, а также высокоразмерных векторных представлений (эмбеддингов)
для обеспечения возможностей семантического поиска и RAG-архитектуры.
"""

import uuid
from datetime import datetime, UTC

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from pgvector.sqlalchemy import Vector

from src.models.base import Base


class Vacancy(Base):
    """
    ORM-модель целевой вакансии.

    Сохраняет структурированные данные о вакансии, полученные из внешних источников
    (например, платформы HH.ru), и векторное представление её требований для последующего
    интеллектуального сопоставления с профилем кандидата (Gap-анализ).

    Attributes:
        id (uuid.UUID): Внутренний уникальный первичный ключ вакансии.
        external_id (str): Внешний идентификатор (ID на сторонней платформе или сгенерированный хэш).
        title (str): Название целевой позиции.
        raw_requirements (str): Структурированный текст бизнес-требований и описания вакансии.
        req_embedding (list[float] | None): Векторное представление требований (размерность 1536)
                                            для интеграции с векторными СУБД (pgvector).
        parsed_at (datetime): Метка времени сохранения и парсинга вакансии (в UTC без привязки к зоне).
        sessions (list[InterviewSession]): Навигационная связь один-ко-многим с сессиями мок-интервью,
                                           проведенными по данной вакансии.
    """
    __tablename__ = "vacancies"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    external_id: Mapped[str] = mapped_column(String(100), unique=True)
    title: Mapped[str] = mapped_column(String(255))
    raw_requirements: Mapped[str] = mapped_column(Text)
    req_embedding: Mapped[list[float] | None] = mapped_column(Vector(1536))
    parsed_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(UTC).replace(tzinfo=None))

    sessions = relationship("InterviewSession", back_populates="vacancy")