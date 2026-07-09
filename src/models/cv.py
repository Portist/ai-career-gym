"""
Модуль реляционной модели данных для работы с резюме кандидатов.

Определяет структуру таблицы `cv_documents` для хранения метаданных резюме,
включая ссылки на физические бинарные файлы в объектном S3-хранилище (MinIO),
извлеченный неструктурированный текст и структурированное JSON-представление навыков.
"""

import uuid
from datetime import datetime, UTC

from sqlalchemy import String, Text, Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import JSONB

from src.models.base import Base


class CVDocument(Base):
    """
    ORM-модель документа резюме (CV) пользователя.

    Attributes:
        id (uuid.UUID): Уникальный первичный ключ документа.
        user_id (uuid.UUID): Внешний ключ, связывающий резюме с профилем владельца (каскадное удаление).
        title (str): Название загруженного файла или пользовательский заголовок резюме.
        s3_key (str): Уникальный ключ (путь) к оригинальному PDF-файлу в объектном хранилище S3.
        raw_text (str | None): Полный распознанный текст, извлеченный из исходного документа.
        skills (dict | None): Структурированный список навыков в формате JSONB для поддержки сложных SQL-запросов.
        is_active (bool): Флаг активности, указывающий, используется ли данное резюме по умолчанию.
        created_at (datetime): Метка времени загрузки резюме в систему (в часовом поясе UTC).
        user (User): Двусторонняя навигационная связь с ORM-моделью пользователя.
    """
    __tablename__ = "cv_documents"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(255))
    s3_key: Mapped[str] = mapped_column(String(512))
    raw_text: Mapped[str | None] = mapped_column(Text)
    skills: Mapped[dict | None] = mapped_column(JSONB)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(UTC).replace(tzinfo=None))

    user = relationship("User", back_populates="cvs")