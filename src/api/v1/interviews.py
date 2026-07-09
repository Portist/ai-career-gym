"""
Модуль API для управления сессиями собеседований.

Реализует инициализацию интервью, обработку ответов пользователя,
управление ветвлением диалогового контекста (state machine)
и проведение gap-анализа профиля кандидата на базе LLM.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from src.core.database import get_db_session
from src.models.cv import CVDocument
from src.models.vacancy import Vacancy
from src.models.interview import InterviewSession, InterviewTurn
from src.schemas.interview import (
    InterviewStartRequest,
    InterviewSessionResponse,
    InterviewTurnResponse,
    AnswerSubmitRequest,
    NextTurnResponse,
    GapAnalysisResponse,
    FreeChatRequest,
    FreeChatResponse
)
from src.services.llm import (
    generate_first_question,
    evaluate_and_generate_next,
    analyze_gaps,
    answer_free_question
)

router = APIRouter(prefix="/interviews", tags=["Interviews"])


@router.get(
    "/analyze-gaps/{cv_id}/{vacancy_id}",
    response_model=GapAnalysisResponse,
    status_code=status.HTTP_200_OK,
    summary="Генерация gap-анализа",
    description="Сравнивает текст резюме с требованиями вакансии и формирует структурированную сводку соответствия."
)
async def get_gap_analysis(
        cv_id: uuid.UUID,
        vacancy_id: uuid.UUID,
        db: AsyncSession = Depends(get_db_session)
) -> GapAnalysisResponse:
    """
    Формирует аналитическую сводку по профилю кандидата на основе резюме и вакансии.

    Args:
        cv_id (uuid.UUID): Идентификатор загруженного резюме.
        vacancy_id (uuid.UUID): Идентификатор сохраненной вакансии.
        db (AsyncSession): Асинхронная сессия подключения к базе данных.

    Returns:
        GapAnalysisResponse: Объект, содержащий структурированный текст gap-анализа.

    Raises:
        HTTPException (404): Если резюме или вакансия не найдены в БД.
        HTTPException (502): При сбоях генерации ответа нейросетью.
    """
    cv_obj = (await db.execute(select(CVDocument).where(CVDocument.id == cv_id))).scalar_one_or_none()
    vacancy_obj = (await db.execute(select(Vacancy).where(Vacancy.id == vacancy_id))).scalar_one_or_none()

    if not cv_obj or not vacancy_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Резюме или вакансия не найдены в базе данных."
        )

    try:
        gap_text = await analyze_gaps(cv_obj.raw_text, vacancy_obj.raw_requirements)
        return GapAnalysisResponse(gap_text=gap_text)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Ошибка при обращении к нейросети для анализа: {str(e)}"
        )


@router.post(
    "/start",
    response_model=InterviewSessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Запуск нового собеседования",
    description="Инициализирует сессию собеседования и генерирует первый вводный вопрос от ИИ."
)
async def start_interview(
        request: InterviewStartRequest,
        db: AsyncSession = Depends(get_db_session)
) -> InterviewSessionResponse:
    """
    Создает новую сессию собеседования и инициирует первый шаг диалога.

    Args:
        request (InterviewStartRequest): DTO с параметрами запуска (идентификаторы и имя).
        db (AsyncSession): Асинхронная сессия подключения к базе данных.

    Returns:
        InterviewSessionResponse: Модель с данными созданной сессии и первым вопросом.

    Raises:
        HTTPException (404): Если связанные объекты (резюме или вакансия) отсутствуют.
        HTTPException (502): При ошибке генерации первого вопроса нейросетью.
    """
    cv_obj = (await db.execute(select(CVDocument).where(
        CVDocument.id == request.cv_id,
        CVDocument.user_id == request.user_id
    ))).scalar_one_or_none()

    vacancy_obj = (await db.execute(select(Vacancy).where(Vacancy.id == request.vacancy_id))).scalar_one_or_none()

    if not cv_obj or not vacancy_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Связанные объекты резюме или вакансии не найдены."
        )

    try:
        first_question_text = await generate_first_question(
            cv_text=cv_obj.raw_text,
            vacancy_requirements=vacancy_obj.raw_requirements,
            telegram_name=request.telegram_name
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Ошибка генерации первого вопроса: {str(e)}"
        )

    new_session = InterviewSession(
        user_id=request.user_id,
        cv_id=request.cv_id,
        vacancy_id=request.vacancy_id,
        status="in_progress"
    )
    db.add(new_session)
    await db.flush()

    first_turn = InterviewTurn(
        session_id=new_session.id,
        step_number=1,
        sub_step_number=0,
        question_text=first_question_text
    )
    db.add(first_turn)
    await db.commit()

    await db.refresh(new_session)
    await db.refresh(first_turn)

    return InterviewSessionResponse(
        id=new_session.id,
        status=new_session.status,
        started_at=new_session.started_at,
        first_question=InterviewTurnResponse.model_validate(first_turn)
    )


@router.post(
    "/{session_id}/answer",
    response_model=NextTurnResponse,
    status_code=status.HTTP_200_OK,
    summary="Обработка ответа кандидата",
    description="Оценивает текущий ответ пользователя и определяет следующий шаг диалога."
)
async def submit_answer(
        session_id: uuid.UUID,
        answer_in: AnswerSubmitRequest,
        db: AsyncSession = Depends(get_db_session)
) -> NextTurnResponse:
    """
    Основной контроллер диалогового процесса интервью.

    Сохраняет ответ пользователя, запрашивает оценку у нейросети с учетом истории
    диалога и формирует следующий вопрос или завершает сессию.

    Args:
        session_id (uuid.UUID): Идентификатор активной сессии интервью.
        answer_in (AnswerSubmitRequest): Объект, содержащий текст ответа кандидата.
        db (AsyncSession): Асинхронная сессия подключения к базе данных.

    Returns:
        NextTurnResponse: Структура данных с оценкой ответа и следующим шагом.

    Raises:
        HTTPException (400): Если сессия не найдена, завершена или нарушена логика шагов.
        HTTPException (502): При сбоях генерации ответа или оценки нейросетью.
    """
    query = select(InterviewSession).where(InterviewSession.id == session_id).options(
        joinedload(InterviewSession.turns),
        joinedload(InterviewSession.vacancy),
        joinedload(InterviewSession.cv)
    )
    result = await db.execute(query)
    session = result.unique().scalar_one_or_none()

    if not session or session.status == "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Сессия не найдена или уже завершена."
        )

    sorted_turns = sorted(session.turns, key=lambda t: (t.step_number, t.sub_step_number))
    current_turn = sorted_turns[-1] if sorted_turns else None

    if not current_turn or current_turn.user_answer_text is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Активный шаг диалога не найден или ответ на него уже предоставлен."
        )

    # Подготовка исторического контекста диалога для LLM
    history_data = [{"question": t.question_text, "answer": t.user_answer_text} for t in sorted_turns[:-1]]

    try:
        ai_res = await evaluate_and_generate_next(
            cv_text=session.cv.raw_text,
            vacancy_requirements=session.vacancy.raw_requirements,
            history_turns=history_data,
            current_answer=answer_in.user_answer_text
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Ошибка оценки ответа нейросетью: {str(e)}"
        )

    current_turn.user_answer_text = answer_in.user_answer_text
    current_turn.ai_score = ai_res["score"]

    # Константа, определяющая максимальное количество тематических блоков в одной сессии
    MAX_TOPICS = 5

    # Проверка условий окончания собеседования: тема исчерпана и достигнут лимит тем
    is_finished = ai_res["is_topic_finished"] and current_turn.step_number >= MAX_TOPICS

    if is_finished:
        session.status = "completed"
        all_scores = [t.ai_score for t in session.turns if t.ai_score is not None] + [ai_res["score"]]
        session.overall_score = round(sum(all_scores) / len(all_scores))
        await db.commit()

        return NextTurnResponse(
            session_id=session.id,
            evaluated_step=current_turn.step_number,
            evaluated_sub_step=current_turn.sub_step_number,
            ai_score=ai_res["score"],
            feedback=ai_res["feedback"],
            ideal_answer=ai_res["ideal_answer"],
            next_step_number=current_turn.step_number,
            next_sub_step_number=current_turn.sub_step_number,
            next_question_text="Собеседование успешно завершено. Спасибо за участие.",
            is_finished=True
        )

    # Маршрутизация диалога: переход к следующей теме или углубление в текущую
    if ai_res["is_topic_finished"]:
        next_step = current_turn.step_number + 1
        next_sub = 0
    else:
        next_step = current_turn.step_number
        next_sub = current_turn.sub_step_number + 1

    next_turn = InterviewTurn(
        session_id=session.id,
        step_number=next_step,
        sub_step_number=next_sub,
        question_text=ai_res["next_question"]
    )
    db.add(next_turn)
    await db.commit()

    return NextTurnResponse(
        session_id=session.id,
        evaluated_step=current_turn.step_number,
        evaluated_sub_step=current_turn.sub_step_number,
        ai_score=ai_res["score"],
        feedback=ai_res["feedback"],
        ideal_answer=ai_res["ideal_answer"],
        next_step_number=next_step,
        next_sub_step_number=next_sub,
        next_question_text=ai_res["next_question"],
        is_finished=False
    )


@router.post(
    "/free-chat",
    response_model=FreeChatResponse,
    status_code=status.HTTP_200_OK,
    summary="Свободное общение с ИИ-ментором",
    description="Позволяет задать произвольный вопрос ИИ вне контекста собеседования."
)
async def free_chat_endpoint(request: FreeChatRequest) -> FreeChatResponse:
    """
    Обрабатывает запросы свободного диалога с нейросетью вне контекста интервью.

    Args:
        request (FreeChatRequest): Объект запроса, содержащий текст вопроса.

    Returns:
        FreeChatResponse: Объект с ответом, сгенерированным нейросетью.

    Raises:
        HTTPException (502): При ошибке генерации ответа LLM-провайдером.
    """
    try:
        answer = await answer_free_question(request.question)
        return FreeChatResponse(answer=answer)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Ошибка генерации ответа: {str(e)}"
        )