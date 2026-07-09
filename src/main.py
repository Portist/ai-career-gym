"""
Точка входа приложения (Main Application Entry Point).

Инициализирует веб-сервер FastAPI, регистрирует маршрутизаторы (routers)
для различных доменов бизнес-логики API и настраивает раздачу статических файлов.
"""

import sys
import asyncio

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from src.core.config import settings
import src.models  # Импорт для гарантии регистрации метаданных ORM при запуске

from src.api.v1.users import router as users_router
from src.api.v1.cv import router as cv_router
from src.api.v1.vacancies import router as vacancies_router
from src.api.v1.interviews import router as interviews_router
from src.api.v1.cv_builder import router as cv_builder_router


# Установка специфичной политики цикла событий для Windows.
# Критически важно для корректной работы асинхронных драйверов БД под Windows (ProactorEventLoop).
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())


# Инициализация основного объекта ASGI-приложения FastAPI
app = FastAPI(
    title=settings.PROJECT_NAME,
    description="REST API сервиса для проведения интеллектуальных имитационных технических собеседований.",
    version="1.0.0",
    debug=settings.DEBUG
)

# Монтирование директории для раздачи статических файлов (например, сгенерированных PDF-резюме)
app.mount("/static", StaticFiles(directory="static"), name="static")

# Регистрация маршрутизаторов (Routers) бизнес-логики с указанием базового префикса API
app.include_router(users_router, prefix="/api/v1")
app.include_router(cv_router, prefix="/api/v1")
app.include_router(vacancies_router, prefix="/api/v1")
app.include_router(interviews_router, prefix="/api/v1")
app.include_router(cv_builder_router, prefix="/api/v1")


@app.get("/health", tags=["System"])
async def health_check() -> dict[str, str]:
    """
    Эндпоинт для мониторинга работоспособности сервиса (Health Check).

    Может использоваться внешними оркестраторами (Kubernetes, Docker)
    и балансировщиками нагрузки для проверки доступности узла.

    Returns:
        dict[str, str]: JSON-объект, содержащий информацию о статусе приложения,
                        внутреннем названии проекта и текущем режиме работы (debug/production).
    """
    return {
        "status": "ok",
        "project": settings.PROJECT_NAME,
        "mode": "debug" if settings.DEBUG else "production"
    }