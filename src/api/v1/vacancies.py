"""
Модуль API для обработки и сохранения вакансий.

Обеспечивает прием сырых данных вакансии через текст, загруженный файл
или прямую ссылку на платформу HH.ru. Осуществляет структурирование информации
с помощью больших языковых моделей (LLM) и ее сохранение в реляционную базу данных.
"""

import uuid
import re
import time
import aiohttp

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.core.database import get_db_session
from src.models.vacancy import Vacancy
from src.schemas.vacancy import VacancyResponse
from src.services.parser import extract_text_from_file
from src.services.llm import parse_raw_vacancy_with_llm

router = APIRouter(prefix="/vacancies", tags=["Vacancies"])

# Глобальные переменные для кэширования OAuth-токена HH.ru в оперативной памяти
_hh_access_token: str | None = None
_hh_token_expires_at: float = 0


async def get_hh_access_token() -> str | None:
    """
    Получает OAuth токен приложения (Client Credentials) от API HH.ru.

    Токен кэшируется в оперативной памяти до истечения его срока действия,
    чтобы избежать избыточных сетевых запросов при массовой обработке.

    Returns:
        str | None: Строка с токеном доступа (access_token) или None в случае ошибки/отсутствия ключей.
    """
    global _hh_access_token, _hh_token_expires_at

    if not settings.HH_CLIENT_ID or not settings.HH_CLIENT_SECRET:
        return None

    # Возврат кэшированного токена, если до окончания срока действия осталось более 60 секунд
    if _hh_access_token and time.time() < _hh_token_expires_at:
        return _hh_access_token

    url = "https://api.hh.ru/token"
    payload = {
        "grant_type": "client_credentials",
        "client_id": settings.HH_CLIENT_ID,
        "client_secret": settings.HH_CLIENT_SECRET
    }

    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "User-Agent": "AICareerGym/1.0 (iliasupron@gmail.com)"
    }

    async with aiohttp.ClientSession() as session:
        async with session.post(url, data=payload, headers=headers) as resp:
            if resp.status == 200:
                data = await resp.json()
                _hh_access_token = data.get("access_token")
                # Токен действителен expires_in секунд (стандартно 14 дней)
                _hh_token_expires_at = time.time() + data.get("expires_in", 1209600) - 60
                return _hh_access_token
            else:
                error_text = await resp.text()
                print(f"Ошибка авторизации HH.ru: {error_text}")
                return None


async def fetch_hh_vacancy_data(vacancy_id: str) -> str:
    """
    Асинхронно извлекает данные о вакансии с использованием открытого API HH.ru.

    Args:
        vacancy_id (str): Уникальный числовой идентификатор вакансии на платформе.

    Returns:
        str: Форматированный текст, содержащий название, компанию, зарплату,
             ключевые навыки и очищенное описание вакансии.

    Raises:
        ValueError: При ошибке 404 (вакансия не найдена), 403 (ошибка авторизации)
                    или других нестандартных HTTP-статусах.
    """
    url = f"https://api.hh.ru/vacancies/{vacancy_id}"

    headers = {
        "User-Agent": "AICareerGym/1.0 (iliasupron@gmail.com)"
    }

    token = await get_hh_access_token()
    if token:
        headers["Authorization"] = f"Bearer {token}"

    async with aiohttp.ClientSession() as session:
        async with session.get(url, headers=headers) as resp:
            if resp.status == 200:
                data = await resp.json()

                title = data.get("name", "Не указано")
                employer = data.get("employer", {}).get("name", "Не указана")

                salary_data = data.get("salary")
                salary = "Не указана"
                if salary_data:
                    sal_from = salary_data.get("from")
                    sal_to = salary_data.get("to")
                    currency = salary_data.get("currency", "руб.")
                    if sal_from and sal_to:
                        salary = f"от {sal_from} до {sal_to} {currency}"
                    elif sal_from:
                        salary = f"от {sal_from} {currency}"
                    elif sal_to:
                        salary = f"до {sal_to} {currency}"

                skills = ", ".join([s.get("name", "") for s in data.get("key_skills", [])])

                # Очистка HTML-тегов из описания вакансии для корректной передачи в LLM
                description_html = data.get("description", "")
                description_clean = re.sub(r'<[^>]+>', ' ', description_html)

                raw_text = (
                    f"Название вакансии: {title}\n"
                    f"Компания: {employer}\n"
                    f"Зарплата: {salary}\n"
                    f"Ключевые навыки: {skills}\n\n"
                    f"Описание:\n{description_clean}"
                )
                return raw_text

            elif resp.status == 404:
                raise ValueError("Вакансия не найдена на HH.ru (возможно, она удалена или в архиве).")
            elif resp.status == 403:
                err_body = await resp.text()
                raise ValueError(f"Доступ запрещен (403). Проверьте Client ID/Secret в настройках. Ответ: {err_body}")
            else:
                raise ValueError(f"Ошибка ответа API HH.ru. Статус: {resp.status}")


@router.post(
    "/analyze",
    status_code=status.HTTP_201_CREATED,
    response_model=VacancyResponse,
    summary="Анализ и сохранение вакансии",
    description="Принимает текст, ссылку на HH.ru или документ, структурирует ИИ и сохраняет в базу."
)
async def analyze_and_save_vacancy(
        text: str = Form(None),
        file: UploadFile = File(None),
        db: AsyncSession = Depends(get_db_session)
) -> Vacancy:
    """
    Обрабатывает входные данные вакансии, делегирует извлечение сущностей нейросети
    и сохраняет нормализованный результат в базу данных.

    Поддерживает загрузку из файла, вставку чистого текста или автоматический парсинг
    данных с платформы HH.ru по переданной ссылке/идентификатору.

    Args:
        text (str, optional): Текст вакансии или ссылка на HH.ru.
        file (UploadFile, optional): Загруженный файл с описанием вакансии.
        db (AsyncSession): Асинхронная сессия подключения к базе данных.

    Returns:
        Vacancy: ORM-объект сохраненной вакансии со структурированными требованиями.

    Raises:
        HTTPException (400): Если отсутствуют входные данные, текст слишком короткий
                             или возникла ошибка при запросе к HH.ru.
        HTTPException (502): При ошибках взаимодействия с нейросетью.
    """
    if not text and not file:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Необходимо передать текст вакансии, ссылку на HH.ru или прикрепить файл."
        )

    # Определение источника и извлечение исходного текста
    if file:
        raw_text = await extract_text_from_file(file)
    else:
        raw_text = text.strip()

        # Анализ переданного текста на наличие ссылок или идентификаторов вакансий HH.ru
        hh_match = re.search(r'hh\.ru/vacancy/(\d+)', raw_text.lower())
        vacancy_id = None

        if hh_match:
            vacancy_id = hh_match.group(1)
        elif raw_text.isdigit() and len(raw_text) >= 6:
            vacancy_id = raw_text

        if vacancy_id:
            try:
                raw_text = await fetch_hh_vacancy_data(vacancy_id)
            except Exception as e:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Ошибка загрузки вакансии с HH.ru: {str(e)}"
                )

    if len(raw_text) < 50:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Предоставленный текст вакансии слишком короткий для корректного анализа."
        )

    try:
        structured_data = await parse_raw_vacancy_with_llm(raw_text)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Ошибка обработки текста ИИ: {str(e)}"
        )

    # Формирование нормализованного текста для последующего использования в Gap-анализе
    final_requirements = (
        f"Зарплата: {structured_data.get('salary', 'Не указана')}\n"
        f"Компания: {structured_data.get('company', 'Неизвестно')}\n"
        f"Ключевые навыки: {structured_data.get('skills', '')}\n\n"
        f"Описание и требования:\n{structured_data.get('clean_description', '')}"
    )

    new_vacancy = Vacancy(
        external_id=str(uuid.uuid4())[:18],
        title=structured_data.get("title", "Позиция не определена"),
        raw_requirements=final_requirements
    )

    db.add(new_vacancy)
    await db.commit()
    await db.refresh(new_vacancy)

    return new_vacancy