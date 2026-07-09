"""
Инициализационный модуль пакета реляционных моделей данных (ORM).

Обеспечивает единую точку входа для централизованного импорта сущностей базы данных,
а также гарантирует их предварительную регистрацию в глобальном пространстве
метаданных SQLAlchemy (Base.metadata), что критически важно для корректной
автогенерации миграций инструментом Alembic.
"""

from .base import Base
from .user import User
from .cv import CVDocument
from .vacancy import Vacancy
from .interview import InterviewSession, InterviewTurn

# Явное определение публичного АПИ пакета.
# Ограничивает список объектов, экспортируемых при использовании конструкции `from src.models import *`.
__all__ = [
    "Base",
    "User",
    "CVDocument",
    "Vacancy",
    "InterviewSession",
    "InterviewTurn",
]