"""
Модуль реляционных моделей для управления процессом собеседований.

Содержит ORM-сущности для хранения метаданных сессии (общего контекста),
а также детализации каждого отдельного шага диалога (вопрос, ответ, оценка),
что позволяет восстанавливать историю мок-интервью и проводить аналитику.
"""

import uuid
from datetime import datetime, UTC

from sqlalchemy import String, Integer, Text, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base


class InterviewSession(Base):
    """
    ORM-модель сессии мок-интервью.

    Объединяет пользователя, выбранное резюме и целевую вакансию в единый
    контекст для проведения персонализированного технического собеседования.

    Attributes:
        id (uuid.UUID): Уникальный первичный ключ сессии.
        user_id (uuid.UUID): Внешний ключ профиля кандидата (каскадное удаление).
        cv_id (uuid.UUID): Внешний ключ используемого резюме (защищен от удаления правилом RESTRICT).
        vacancy_id (uuid.UUID): Внешний ключ целевой вакансии (защищен от удаления правилом RESTRICT).
        status (str): Текущий статус жизненного цикла сессии (например, 'created', 'in_progress', 'completed').
        overall_score (int | None): Итоговая средняя оценка за собеседование.
        started_at (datetime): Метка времени инициализации сессии (в UTC без привязки к зоне).
        user (User): Навигационная связь с профилем пользователя.
        vacancy (Vacancy): Навигационная связь с целевой вакансией.
        cv (CVDocument): Односторонняя навигационная связь с документом резюме.
        turns (list[InterviewTurn]): Коллекция всех шагов диалога в рамках данной сессии.
    """
    __tablename__ = "interview_sessions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    cv_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cv_documents.id", ondelete="RESTRICT"))
    vacancy_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vacancies.id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(String(32), default="created")
    overall_score: Mapped[int | None] = mapped_column(Integer)
    started_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(UTC).replace(tzinfo=None))

    user = relationship("User", back_populates="sessions")
    vacancy = relationship("Vacancy", back_populates="sessions")
    cv = relationship("CVDocument")
    turns = relationship("InterviewTurn", back_populates="session", cascade="all, delete-orphan")


class InterviewTurn(Base):
    """
    ORM-модель отдельного шага диалога (итерации) в рамках собеседования.

    Обеспечивает структурное сохранение истории общения, включая сгенерированные
    вопросы, ответы кандидата и оценки, выставленные нейросетью.

    Attributes:
        id (uuid.UUID): Уникальный первичный ключ шага.
        session_id (uuid.UUID): Внешний ключ привязки к родительской сессии собеседования.
        step_number (int): Порядковый номер основной темы или основного вопроса.
        sub_step_number (int): Порядковый номер уточняющего вопроса (follow-up) в рамках текущей темы.
        question_text (str): Текст вопроса, сгенерированный большой языковой моделью (LLM).
        user_answer_text (str | None): Текст ответа, предоставленный кандидатом.
        ai_score (int | None): Численная оценка ответа нейросетью.
        session (InterviewSession): Навигационная связь с родительской сессией.
    """
    __tablename__ = "interview_turns"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("interview_sessions.id", ondelete="CASCADE"))
    step_number: Mapped[int] = mapped_column(Integer)
    sub_step_number: Mapped[int] = mapped_column(Integer, default=0)
    question_text: Mapped[str] = mapped_column(Text)
    user_answer_text: Mapped[str | None] = mapped_column(Text)
    ai_score: Mapped[int | None] = mapped_column(Integer)

    session = relationship("InterviewSession", back_populates="turns")

    __table_args__ = (
        UniqueConstraint('session_id', 'step_number', 'sub_step_number', name='unique_turn_in_session'),
    )