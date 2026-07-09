"""
Модуль интеграции с S3-совместимым объектным хранилищем (MinIO / AWS S3).

Обеспечивает асинхронное и безопасное сохранение бинарных файлов (например,
документов резюме) с автоматической генерацией уникальных ключей доступа (S3 keys)
для предотвращения коллизий имен.
"""

import uuid
import aioboto3
from fastapi import UploadFile

from src.core.config import settings


async def upload_file_to_s3(file: UploadFile, user_id: uuid.UUID) -> str:
    """
    Асинхронно загружает бинарный объект файла в S3-совместимое хранилище.

    Использует aioboto3 для неблокирующей передачи потока данных. Файлы логически
    группируются по идентификатору пользователя (UUID выступает в роли префикса).

    Args:
        file (UploadFile): Загруженный через API бинарный объект файла (FastAPI/Starlette).
        user_id (uuid.UUID): Внутренний уникальный идентификатор профиля пользователя,
                             используемый в качестве виртуальной директории.

    Returns:
        str: Относительный путь (S3 key) к сохраненному файлу внутри бакета,
             сгенерированный на основе алгоритма UUIDv4.

    Raises:
        Exception: При сетевых ошибках, отсутствии доступа к бакету или проблемах
                   с аутентификацией (пробрасываются исключения botocore).
    """
    session = aioboto3.Session()

    # Извлечение исходного расширения файла (с фолбеком для файлов без расширения)
    file_extension = file.filename.split(".")[-1] if "." in file.filename else "bin"

    # Генерация криптографически стойкого уникального имени файла (UUIDv4)
    # Формирование иерархического ключа: <user_id>/<uuid4>.<extension>
    unique_filename = f"{user_id}/{uuid.uuid4()}.{file_extension}"

    # Установка асинхронного соединения с клиентом объектного хранилища
    async with session.client(
            "s3",
            endpoint_url=settings.S3_ENDPOINT_URL,
            aws_access_key_id=settings.S3_ACCESS_KEY,
            aws_secret_access_key=settings.S3_SECRET_KEY,
    ) as s3_client:
        # Потоковая передача файла в бакет с явным указанием MIME-типа
        # для корректного отображения файлов при прямом скачивании
        await s3_client.upload_fileobj(
            file.file,
            settings.S3_BUCKET_NAME,
            unique_filename,
            ExtraArgs={"ContentType": file.content_type}
        )

    return unique_filename