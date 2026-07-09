"""
Модуль реляционной модели данных пользователя.

Определяет структуру таблицы `users` для хранения профилей кандидатов,
зарегистрированных через интеграцию с мессенджером Telegram. Обеспечивает
связи один-ко-многим с загруженными резюме и сессиями собеседований.
"""

import uuid
from datetime import datetime, UTC

from sqlalchemy import BigInteger, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base


class User(Base):
    """
    ORM-модель профиля пользователя системы.

    Attributes:
        id (uuid.UUID): Внутренний уникальный первичный ключ пользователя.
        tg_id (int): Внешний уникальный идентификатор пользователя в Telegram (BigInteger).
        username (str | None): Опциональное имя пользователя (username) в мессенджере.
        created_at (datetime): Метка времени регистрации пользователя в системе (в UTC без привязки к зоне).
        cvs (list[CVDocument]): Навигационная связь один-ко-многим с загруженными резюме.
                                Включает каскадное удаление (delete-orphan) связанных документов.
        sessions (list[InterviewSession]): Навигационная связь один-ко-многим с историей сессий мок-интервью.
    """
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    tg_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    username: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(UTC).replace(tzinfo=None))

    cvs = relationship("CVDocument", back_populates="user", cascade="all, delete-orphan")
    sessions = relationship("InterviewSession", back_populates="user")