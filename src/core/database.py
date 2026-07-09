"""
Модуль инициализации базы данных.

Настраивает драйвер асинхронного подключения с использованием SQLAlchemy,
создает глобальную фабрику сессий и предоставляет функцию-генератор для управления
жизненным циклом транзакций через паттерн внедрения зависимостей (Dependency Injection) в FastAPI.
"""

from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from src.core.config import settings

# Инициализация асинхронного движка SQLAlchemy.
# Параметр echo транслирует SQL-запросы в консоль при активном режиме отладки (DEBUG).
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    future=True,
)

# Глобальная фабрика для создания изолированных объектов AsyncSession.
# Параметр expire_on_commit=False критически важен для асинхронной среды:
# он предотвращает истечение срока действия ORM-объектов после коммита транзакции,
# что позволяет безопасно обращаться к их атрибутам без синхронной ленивой подгрузки (lazy load).
async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False
)


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Создает и предоставляет изолированную асинхронную сессию базы данных.

    Функция разработана для использования в качестве зависимости (Depends) в FastAPI-роутерах.
    Гарантирует безопасное завершение транзакции и возврат соединения в пул
    после обработки HTTP-запроса независимо от возникновения исключений.

    Yields:
        AsyncSession: Экземпляр асинхронной сессии для выполнения SQL-запросов.
    """
    async with async_session_maker() as session:
        try:
            yield session
        finally:
            await session.close()