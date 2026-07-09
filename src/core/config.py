"""
Модуль конфигурации приложения.

Отвечает за строгую типизацию, валидацию и безопасную загрузку
переменных окружения для настройки всех компонентов системы (СУБД,
объектное хранилище, интеграции со сторонними API).
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Основной класс конфигурации системы, унаследованный от Pydantic BaseSettings.

    Значения атрибутов автоматически подгружаются и валидируются из файла
    окружения (.env) или системных переменных.

    Attributes:
        PROJECT_NAME (str): Название проекта.
        DEBUG (bool): Флаг режима отладки (по умолчанию False).
        POSTGRES_USER (str): Имя пользователя базы данных PostgreSQL.
        POSTGRES_PASSWORD (str): Пароль пользователя базы данных.
        POSTGRES_DB (str): Название базы данных PostgreSQL.
        POSTGRES_HOST (str): Хост (адрес) сервера базы данных.
        POSTGRES_PORT (int): Порт для подключения к базе данных.
        DATABASE_URL (str): Полная строка подключения к БД (DSN) для SQLAlchemy.
        GEMINI_API_KEY (str): Ключ авторизации для доступа к API Google Gemini.
        S3_ENDPOINT_URL (str): URL-адрес конечной точки объектного хранилища MinIO.
        S3_ACCESS_KEY (str): Идентификатор ключа доступа (Access Key) для S3.
        S3_SECRET_KEY (str): Секретный ключ (Secret Key) для S3.
        S3_BUCKET_NAME (str): Название бакета для хранения пользовательских файлов.
        HH_CLIENT_ID (str | None): Идентификатор клиентского приложения для OAuth API HeadHunter.
        HH_CLIENT_SECRET (str | None): Секретный ключ клиентского приложения для OAuth API HeadHunter.
    """
    PROJECT_NAME: str
    DEBUG: bool = False

    # Параметры подключения к реляционной базе данных PostgreSQL
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_DB: str
    POSTGRES_HOST: str
    POSTGRES_PORT: int
    DATABASE_URL: str

    # Интеграция с большими языковыми моделями
    GEMINI_API_KEY: str

    # Параметры подключения к S3-совместимому хранилищу (MinIO)
    S3_ENDPOINT_URL: str
    S3_ACCESS_KEY: str
    S3_SECRET_KEY: str
    S3_BUCKET_NAME: str

    # Учетные данные для интеграции с API HeadHunter (OAuth 2.0)
    HH_CLIENT_ID: str | None = None
    HH_CLIENT_SECRET: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


# Глобальный экземпляр настроек, инициализируемый при импорте модуля
settings = Settings()