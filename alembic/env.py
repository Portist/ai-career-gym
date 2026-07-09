"""
Конфигурация окружения Alembic.

Обеспечивает подключение к базе данных и регистрацию метаданных ORM-моделей
для автоматической генерации и применения миграций. Адаптировано для работы
с асинхронным драйвером SQLAlchemy (asyncpg).
"""

import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

from src.core.config import settings
from src.models.base import Base

# Импорт моделей необходим для их корректной регистрации в Base.metadata.
# Без явного импорта Alembic не сможет отследить изменения в схеме базы данных.
import src.models.user
import src.models.cv
import src.models.vacancy
import src.models.interview

# Получение объекта конфигурации Alembic, предоставляющего доступ к значениям в alembic.ini.
config = context.config

# Настройка логирования из конфигурационного файла, если он задан.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Динамическое переопределение URL базы данных значениями из переменных окружения.
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)

# Регистрация метаданных для возможности автогенерации миграций (--autogenerate).
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """
    Запуск миграций в 'offline' режиме.

    В данном режиме сценарий настраивает контекст только с использованием URL,
    не создавая полноценного подключения к БД (Engine). Вызовы миграций
    конвертируются в текстовые SQL-инструкции (dump).
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """
    Применение миграций с использованием синхронного соединения.

    Args:
        connection (Connection): Синхронный объект соединения SQLAlchemy.
    """
    context.configure(connection=connection, target_metadata=target_metadata)

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """
    Создание асинхронного движка и запуск миграций.

    Устанавливает соединение с использованием async_engine и делегирует
    выполнение миграций синхронной функции `do_run_migrations` через `run_sync`.
    Используется NullPool для предотвращения удержания соединений после миграции.
    """
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """
    Запуск миграций в 'online' режиме.

    Инициализирует цикл событий asyncio для выполнения асинхронного
    подключения к базе данных и применения миграций.
    """
    asyncio.run(run_async_migrations())


# Выбор режима запуска на основе аргументов командной строки Alembic.
if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()