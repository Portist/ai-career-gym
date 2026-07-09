"""
Модуль API для работы с резюме пользователей.

Реализует эндпоинты для загрузки PDF-документов, извлечения текстовых данных
и сохранения исходного файла в объектное хранилище S3 с последующей регистрацией
метаданных в реляционной базе данных.
"""

import uuid
import urllib.parse

from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db_session
from src.models.cv import CVDocument
from src.schemas.cv import CVResponse
from src.services.s3 import upload_file_to_s3
from src.services.parser import extract_text_from_file

router = APIRouter(prefix="/cv", tags=["CV Documents"])


@router.post(
    "/upload/{user_id}",
    response_model=CVResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Загрузка резюме кандидата",
    description="Извлекает текст из загруженного PDF-файла, сохраняет бинарный объект в S3 и создает запись в БД."
)
async def upload_cv(
        user_id: uuid.UUID,
        file: UploadFile = File(...),
        db: AsyncSession = Depends(get_db_session)
):
    """
    Обрабатывает процесс загрузки и сохранения файла резюме.

    Args:
        user_id (uuid.UUID): Уникальный идентификатор владельца резюме.
        file (UploadFile): Бинарный поток загружаемого PDF-файла.
        db (AsyncSession): Асинхронная сессия подключения к базе данных.

    Returns:
        CVDocument: ORM-объект сохраненного резюме с присвоенным идентификатором.

    Raises:
        HTTPException (400): Если загруженный файл не является PDF-документом.
        HTTPException (500): При сбоях парсинга текста или загрузки объекта в S3.
    """
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Поддерживается загрузка только файлов в формате PDF."
        )

    try:
        raw_text = await extract_text_from_file(file)

        if not raw_text.strip():
            raw_text = "Текст не распознан. Возможно, документ представляет собой отсканированное изображение."
    except Exception as parse_error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ошибка при извлечении текста из PDF: {str(parse_error)}"
        )

    # Сброс указателя потока в начало для последующей передачи в клиент MinIO
    await file.seek(0)

    try:
        s3_key = await upload_file_to_s3(file, user_id)
    except Exception as s3_error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ошибка сохранения файла в облачное хранилище: {str(s3_error)}"
        )

    # Декодирование имени файла для предотвращения ошибок длины из-за URL-форматирования
    clean_title = urllib.parse.unquote(file.filename)

    new_cv = CVDocument(
        user_id=user_id,
        title=clean_title,
        s3_key=s3_key,
        raw_text=raw_text,
        is_active=True
    )

    db.add(new_cv)
    await db.commit()
    await db.refresh(new_cv)

    return new_cv