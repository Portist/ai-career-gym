"""
Скрипт для интеграционного тестирования эндпоинта генерации PDF.

Эмулирует POST-запрос от Telegram Web App (TWA) к микросервису cv-builder,
передавая тестовый JSON-объект (Payload) с моковыми данными кандидата
для проверки работы шаблонизатора Jinja2 и движка Playwright.
"""

import requests
import uuid


def test_generate_pdf() -> None:
    """
    Формирует тестовую полезную нагрузку, отправляет синхронный HTTP-запрос
    к локальному API и выводит результат генерации в консоль.
    """
    # Генерация случайного идентификатора пользователя для изоляции тестовых файлов
    user_id = str(uuid.uuid4())
    url = f"http://127.0.0.1:8000/api/v1/cv-builder/generate/{user_id}"

    # Моковые данные (DTO), строго соответствующие схеме CVGenerateRequest
    test_payload = {
        "full_name": "Тест Тестович (Интеграционный)",
        "desired_position": "Junior System Analyst",
        "location": "Москва",
        "ready_to_relocate": True,
        "telegram": "@test_user",
        "skills": ["BPMN", "UML", "REST API", "SQL", "PostgreSQL"],
        "about": "Инициативный аналитик. Готов к сложным задачам и быстрому обучению.",
        "experience": [
            {
                "company": "Tech Corp",
                "position": "Стажер-аналитик",
                "period": "Сентябрь 2023 - Май 2024",
                "duration": "9 месяцев",
                "description": "- Сбор требований\n- Проектирование REST API\n- Написание ТЗ"
            }
        ],
        "education": [
            {
                "year": "2025",
                "institution": "Технический Университет",
                "faculty": "Информатика и вычислительная техника"
            }
        ],
        "photo_base64": None  # Оставляем None для тестирования фолбека (отсутствия фото)
    }

    print(f"🚀 Отправка запроса на генерацию PDF для пользователя {user_id}...")

    try:
        response = requests.post(url, json=test_payload)

        if response.status_code == 200:
            print("✅ Успех! Ответ сервера:")
            print(response.json())
        else:
            print(f"❌ Ошибка {response.status_code}: {response.text}")

    except requests.exceptions.ConnectionError:
        print("❌ Ошибка соединения. Убедитесь, что сервер FastAPI (uvicorn) запущен на порту 8000.")


if __name__ == "__main__":
    test_generate_pdf()