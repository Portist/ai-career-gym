"""
Утилита для настройки публичного доступа к корзине объектного хранилища.

Применяет политику доступа (Bucket Policy) к бакету MinIO / AWS S3,
разрешая анонимное чтение файлов (s3:GetObject). Это необходимо для того,
чтобы сгенерированные PDF-резюме и фотографии были доступны по прямым ссылкам.
"""

import json
import boto3
from botocore.exceptions import ClientError

from src.core.config import settings


def make_bucket_public() -> None:
    """
    Устанавливает политику публичного чтения (Public Read) для целевой корзины S3.

    Использует параметры подключения и учетные данные из глобальной
    конфигурации приложения (Pydantic Settings), исключая хранение
    секретов в коде скрипта.
    """
    # Инициализация синхронного клиента boto3 (скрипт выполняется единоразово)
    s3_client = boto3.client(
        "s3",
        endpoint_url=settings.S3_ENDPOINT_URL,
        aws_access_key_id=settings.S3_ACCESS_KEY,
        aws_secret_access_key=settings.S3_SECRET_KEY,
        region_name="us-east-1"
    )

    # Декларация политики AWS IAM, разрешающей операцию GetObject для всех пользователей ("Principal": "*")
    bucket_policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Sid": "PublicReadGetObject",
                "Effect": "Allow",
                "Principal": "*",
                "Action": ["s3:GetObject"],
                "Resource": [f"arn:aws:s3:::{settings.S3_BUCKET_NAME}/*"]
            }
        ]
    }

    try:
        # Применение политики к корзине, указанной в .env
        s3_client.put_bucket_policy(
            Bucket=settings.S3_BUCKET_NAME,
            Policy=json.dumps(bucket_policy)
        )
        print(f"✅ Успех! Корзина '{settings.S3_BUCKET_NAME}' теперь публичная.")
    except ClientError as e:
        print(f"❌ Ошибка при обновлении политики корзины: {e}")
    except Exception as e:
        print(f"❌ Непредвиденная ошибка: {e}")


if __name__ == "__main__":
    make_bucket_public()