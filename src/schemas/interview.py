"""
Модуль Pydantic-схем для управления процессом собеседований.

Определяет структуры данных (DTO) для инициализации сессий, валидации ответов кандидата,
получения структурированной обратной связи от ИИ и поддержки режима свободного общения.
"""

import uuid
from pydantic import BaseModel, ConfigDict
from datetime import datetime


class InterviewStartRequest(BaseModel):
    """
    Схема запроса на инициализацию новой сессии собеседования.

    Attributes:
        user_id (uuid.UUID): Уникальный идентификатор пользователя.
        cv_id (uuid.UUID): Идентификатор выбранного резюме (документа).
        vacancy_id (uuid.UUID): Идентификатор целевой вакансии для контекста интервью.
        telegram_name (str): Имя пользователя в мессенджере для персонализации приветствия.
    """
    user_id: uuid.UUID
    cv_id: uuid.UUID
    vacancy_id: uuid.UUID
    telegram_name: str


class AnswerSubmitRequest(BaseModel):
    """
    Схема запроса для отправки ответа кандидата на текущий вопрос интервью.

    Attributes:
        user_answer_text (str): Текстовое содержание ответа пользователя.
    """
    user_answer_text: str


class GapAnalysisResponse(BaseModel):
    """
    Схема ответа с результатами предварительного (Gap) анализа профиля.

    Attributes:
        gap_text (str): Сгенерированный нейросетью аналитический текст,
                        сравнивающий компетенции кандидата с требованиями вакансии.
    """
    gap_text: str


class InterviewTurnResponse(BaseModel):
    """
    Схема ответа, представляющая отдельный шаг диалога (вопрос-ответ).

    Attributes:
        id (uuid.UUID): Уникальный идентификатор шага в базе данных.
        step_number (int): Порядковый номер основной обсуждаемой темы.
        sub_step_number (int): Номер уточняющего вопроса (follow-up) в рамках темы.
        question_text (str): Текст вопроса, сгенерированный нейросетью.
    """
    id: uuid.UUID
    step_number: int
    sub_step_number: int
    question_text: str

    # Разрешает инициализацию Pydantic-модели напрямую из ORM-объектов SQLAlchemy
    model_config = ConfigDict(from_attributes=True)


class InterviewSessionResponse(BaseModel):
    """
    Схема ответа, возвращаемая при успешном запуске новой сессии собеседования.

    Attributes:
        id (uuid.UUID): Уникальный идентификатор созданной сессии.
        status (str): Начальный статус жизненного цикла сессии.
        started_at (datetime): Метка времени инициализации интервью.
        first_question (InterviewTurnResponse): Вложенная DTO-схема с первым вопросом.
    """
    id: uuid.UUID
    status: str
    started_at: datetime
    first_question: InterviewTurnResponse


class NextTurnResponse(BaseModel):
    """
    Комплексная схема ответа, формируемая после проверки ответа кандидата.

    Агрегирует результаты оценки текущего шага и предоставляет метаданные
    для следующего витка диалога.

    Attributes:
        session_id (uuid.UUID): Идентификатор активной сессии собеседования.
        evaluated_step (int): Порядковый номер оцененного шага.
        evaluated_sub_step (int): Порядковый номер оцененного подшага (уточнения).
        ai_score (int): Количественная оценка нейросети за предоставленный ответ (шкала 1-5).
        feedback (str): Развернутая качественная обратная связь по ответу.
        ideal_answer (str | None): Эталонный вариант ответа (формируется при закрытии текущей темы).
        next_step_number (int): Индекс следующего основного шага.
        next_sub_step_number (int): Индекс следующего уточняющего шага.
        next_question_text (str): Текст следующего вопроса для продолжения интервью.
        is_finished (bool): Флаг терминального состояния (полного завершения сессии).
    """
    session_id: uuid.UUID
    evaluated_step: int
    evaluated_sub_step: int
    ai_score: int
    feedback: str
    ideal_answer: str | None
    next_step_number: int
    next_sub_step_number: int
    next_question_text: str
    is_finished: bool

    # Разрешает инициализацию Pydantic-модели напрямую из ORM-объектов SQLAlchemy
    model_config = ConfigDict(from_attributes=True)


class FreeChatRequest(BaseModel):
    """
    Схема запроса для режима ИИ-ментора (свободное неструктурированное общение).

    Attributes:
        question (str): Произвольный вопрос пользователя.
    """
    question: str


class FreeChatResponse(BaseModel):
    """
    Схема ответа от ИИ-ментора.

    Attributes:
        answer (str): Ответ, сгенерированный нейросетью.
    """
    answer: str