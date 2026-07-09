"""
Модуль API для генерации резюме из данных Telegram Web App.

Обеспечивает прием структурированных данных, рендеринг HTML-шаблона с использованием Jinja2
и конвертацию результата в PDF-документ посредством Headless Chromium (Playwright).
Использует пул потоков для выполнения Playwright, изолируя синхронные операции
и обеспечивая стабильную работу в асинхронном контексте FastAPI.
"""
import tempfile
import os
from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from jinja2 import Environment, FileSystemLoader
from playwright.sync_api import sync_playwright

from src.schemas.cv_builder import CVGenerateRequest
from src.services.s3 import upload_file_to_s3

router = APIRouter(prefix="/cv-builder", tags=["CV Builder"])

# Инициализация окружения Jinja2 для загрузки шаблонов
templates_dir = os.path.join(os.path.dirname(__file__), "../../templates")
env = Environment(loader=FileSystemLoader(templates_dir))


def _generate_pdf_sync(html_content: str, output_path: str) -> None:
    """
    Синхронная функция генерации PDF-документа из HTML-кода.

    Выполняется в изолированном потоке для обхода ограничений asyncio
    при работе с Playwright (в частности, на ОС Windows).

    Args:
        html_content (str): Сгенерированный HTML-код резюме.
        output_path (str): Абсолютный путь для сохранения результирующего PDF-файла.
    """
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_content(html_content)
        page.pdf(path=output_path, format="A4", print_background=True)
        browser.close()


@router.post("/generate/{user_id}")
async def generate_cv_pdf(user_id: str, cv_data: CVGenerateRequest) -> dict:
    """
    Обрабатывает POST-запрос на генерацию PDF-версии резюме.

    Args:
        user_id (str): Идентификатор пользователя, запрашивающего генерацию.
        cv_data (CVGenerateRequest): Валидированные данные резюме из Web App.

    Returns:
        dict: Словарь со статусом выполнения и ключом файла (s3_key) в хранилище MinIO.

    Raises:
        HTTPException (500): При ошибках рендеринга, генерации PDF или загрузки в S3.
    """
    pdf_path = None
    try:
        # Рендеринг HTML на основе Jinja2-шаблона
        template = env.get_template("cv_template.html")
        rendered_html = template.render(cv=cv_data)

        # Создание временного файла для сохранения результата работы Playwright
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp_pdf:
            pdf_path = tmp_pdf.name

        # Делегирование блокирующего вызова Playwright в отдельный пул потоков
        await run_in_threadpool(_generate_pdf_sync, rendered_html, pdf_path)

        # Подготовка адаптера-заглушки для совместимости с интерфейсом сервиса S3
        # (функция upload_file_to_s3 ожидает объект, подобный fastapi.UploadFile)
        with open(pdf_path, "rb") as f:
            class DummyUploadFile:
                filename = f"generated_cv_{user_id}.pdf"
                content_type = "application/pdf"
                file = f

            s3_key = await upload_file_to_s3(DummyUploadFile(), user_id)

        return {
            "status": "success",
            "s3_key": s3_key
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка генерации PDF: {str(e)}")
    finally:
        # Гарантированное удаление временного файла при любом исходе
        if pdf_path and os.path.exists(pdf_path):
            os.remove(pdf_path)