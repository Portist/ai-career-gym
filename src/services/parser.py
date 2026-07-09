"""
Модуль сервисного слоя для извлечения неструктурированных текстовых данных.

Обеспечивает обработку файлов различных форматов (TXT, PDF, DOCX)
напрямую из потока байтов в оперативной памяти (in-memory),
исключая накладные расходы на промежуточное сохранение данных на жесткий диск.
"""

import io
import fitz
import docx
from fastapi import HTTPException, UploadFile, status


async def extract_text_from_file(file: UploadFile) -> str:
    """
    Извлекает текстовое содержимое из загруженного документа на основе его расширения.

    Осуществляет маршрутизацию логики парсинга (PyMuPDF для PDF, python-docx для DOCX)
    и декодирование бинарных данных.

    Args:
        file (UploadFile): Загруженный через API бинарный объект файла (FastAPI/Starlette).

    Returns:
        str: Извлеченный текст в виде единой строки.

    Raises:
        HTTPException (400): Если расширение файла не поддерживается системой,
                             используется устаревший формат (.doc) или исходный файл поврежден.
    """
    filename = file.filename.lower()
    content = await file.read()

    try:
        # Прямое декодирование обычного текста
        if filename.endswith(".txt"):
            return content.decode("utf-8")

        # Парсинг PDF с использованием библиотеки PyMuPDF (fitz)
        elif filename.endswith(".pdf"):
            text = ""
            doc = fitz.open(stream=content, filetype="pdf")
            for page in doc:
                text += page.get_text()
            return text

        # Парсинг современных документов Word через python-docx с использованием буфера I/O
        elif filename.endswith(".docx"):
            doc = docx.Document(io.BytesIO(content))
            return "\n".join([paragraph.text for paragraph in doc.paragraphs])

        # Блокировка устаревших бинарных форматов
        elif filename.endswith(".doc"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Устаревший формат .doc не поддерживается. Сохраните файл как .docx или .pdf."
            )

        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Формат файла не поддерживается. Разрешены форматы: .txt, .pdf, .docx."
            )

    except HTTPException:
        # Явный проброс уже сформированных пользовательских исключений
        raise
    except Exception as parse_error:
        # Перехват непредвиденных ошибок (например, битый или зашифрованный архив)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Непредвиденная ошибка при чтении файла: {str(parse_error)}"
        )