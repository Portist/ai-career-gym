"""
Клиентское приложение (Telegram-бот) для сервиса AI Career Gym.

Обеспечивает пользовательский интерфейс, управление состояниями диалога (FSM)
и взаимодействие с REST API бэкенда через асинхронные HTTP-запросы.
"""

import asyncio
import os
import io
import html
import json
import aiohttp
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    Message, InlineKeyboardMarkup, InlineKeyboardButton,
    CallbackQuery, ReplyKeyboardMarkup, KeyboardButton,
    WebAppInfo, BufferedInputFile
)
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

load_dotenv()

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
API_URL = "http://127.0.0.1:8000/api/v1"

bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()


class AppFlow(StatesGroup):
    """
    Определение состояний конечного автомата (FSM) для маршрутизации пользователя.
    """
    idle = State()
    free_chat = State()
    waiting_for_vacancy = State()
    waiting_for_cv = State()
    interview_in_progress = State()


def get_main_menu(has_active_session: bool = False, user_id: str | None = None) -> ReplyKeyboardMarkup:
    """
    Генерирует главную навигационную клавиатуру пользователя.

    Args:
        has_active_session (bool): Флаг наличия приостановленного интервью.
        user_id (str | None): Идентификатор пользователя для формирования URL Web App.

    Returns:
        ReplyKeyboardMarkup: Объект клавиатуры Telegram.
    """
    web_app_url = f"https://clustered-companion-carpool.ngrok-free.dev/static/twa_cv_form.html?uid={user_id}"
    kb = [
        [KeyboardButton(text="📝 Создать резюме", web_app=WebAppInfo(url=web_app_url))],
        [KeyboardButton(text="🎯 Мок-интервью"), KeyboardButton(text="📊 Разбор резюме")],
        [KeyboardButton(text="💬 Задать вопрос ИИ"), KeyboardButton(text="🔄 Обновить данные")]
    ]
    if has_active_session:
        kb.insert(0, [KeyboardButton(text="▶️ Продолжить интервью")])
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)


def get_cancel_menu() -> ReplyKeyboardMarkup:
    """
    Генерирует клавиатуру для возврата в главное меню.

    Returns:
        ReplyKeyboardMarkup: Объект клавиатуры Telegram.
    """
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="🔙 В главное меню")]], resize_keyboard=True)


def get_interview_inline_kb() -> InlineKeyboardMarkup:
    """
    Генерирует инлайн-клавиатуру для управления процессом собеседования.

    Returns:
        InlineKeyboardMarkup: Объект инлайн-клавиатуры Telegram.
    """
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🤷‍♂️ Не знаю ответа", callback_data="answer_dont_know")],
        [InlineKeyboardButton(text="⏸ Пауза (в меню)", callback_data="pause_interview")]
    ])


async def get_or_create_user(tg_id: int) -> str:
    """
    Проверяет наличие пользователя в базе данных через API,
    при необходимости инициирует создание новой записи.

    Args:
        tg_id (int): Идентификатор пользователя в Telegram.

    Returns:
        str: Внутренний UUID пользователя в системе.
    """
    async with aiohttp.ClientSession() as session:
        async with session.get(f"{API_URL}/users/{tg_id}") as response:
            if response.status == 200:
                data = await response.json()
                return data["id"]
            payload = {"tg_id": tg_id}
            async with session.post(f"{API_URL}/users/", json=payload) as create_resp:
                data = await create_resp.json()
                return data["id"]


@dp.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    """Обработчик команды /start. Инициализирует профиль и сбрасывает состояние."""
    user_id = await get_or_create_user(message.from_user.id)
    await state.update_data(user_id=user_id)
    await state.set_state(AppFlow.idle)

    await message.answer(
        "👋 <b>Добро пожаловать в AI Career Gym!</b>\n\n...",
        reply_markup=get_main_menu(user_id=user_id)
    )


@dp.message(F.text == "🔙 В главное меню")
async def back_to_main(message: Message, state: FSMContext):
    """Прерывает текущий процесс и возвращает пользователя в главное меню."""
    user_data = await state.get_data()
    has_session = bool(user_data.get("session_id"))
    user_id = user_data.get("user_id")
    await state.set_state(AppFlow.idle)
    await message.answer(
        "🏠 Вы вернулись в главное меню.",
        reply_markup=get_main_menu(has_active_session=has_session, user_id=user_id)
    )


@dp.message(F.text == "💬 Задать вопрос ИИ")
async def enter_free_chat(message: Message, state: FSMContext):
    """Переводит пользователя в режим свободного общения с ИИ-ментором."""
    await state.set_state(AppFlow.free_chat)
    await message.answer(
        "🧠 <b>Режим ИИ-ментора активирован.</b>\n"
        "Задавайте любые вопросы по технологиям, коду или карьере. "
        "Для выхода нажмите кнопку ниже.",
        reply_markup=get_cancel_menu()
    )


@dp.message(AppFlow.free_chat, F.text)
async def process_free_chat(message: Message, state: FSMContext):
    """Обрабатывает текстовые запросы пользователя в режиме свободного диалога."""
    await bot.send_chat_action(chat_id=message.chat.id, action="typing")
    async with aiohttp.ClientSession() as session:
        async with session.post(f"{API_URL}/interviews/free-chat", json={"question": message.text}) as resp:
            if resp.status == 200:
                data = await resp.json()
                await message.answer(data["answer"])
            else:
                await message.answer("❌ Ошибка соединения с ИИ.")


@dp.message(F.text == "🔄 Обновить данные")
async def request_vacancy(message: Message, state: FSMContext):
    """Инициализирует процесс загрузки новой вакансии и резюме."""
    user_data = await state.get_data()
    user_id = user_data.get("user_id")

    if not user_id:
        user_id = await get_or_create_user(message.from_user.id)

    await state.clear()
    await state.update_data(user_id=user_id)

    await state.set_state(AppFlow.waiting_for_vacancy)

    await message.answer(
        "📋 <b>Шаг 1 из 2: Вакансия</b>\n\n"
        "Отправьте мне <b>ссылку на вакансию с hh.ru</b>, её <b>номер</b>, "
        "скопированный <b>текст</b> или прикрепите файл (<i>.txt, .pdf, .docx</i>).",
        reply_markup=get_cancel_menu()
    )


async def _process_vacancy_upload(message: Message, state: FSMContext, form_data: aiohttp.FormData):
    """
    Внутренняя функция для отправки данных вакансии на бэкенд и обработки ответа.

    Args:
        message (Message): Объект сообщения Telegram.
        state (FSMContext): Текущий контекст конечного автомата.
        form_data (aiohttp.FormData): Подготовленные данные формы (текст или файл).
    """
    msg = await message.answer("⏳ Структурирую вакансию...")
    async with aiohttp.ClientSession() as session:
        async with session.post(f"{API_URL}/vacancies/analyze", data=form_data) as response:
            if response.status in (200, 201):
                data = await response.json()
                await state.update_data(vacancy_id=data["id"])
                await state.set_state(AppFlow.waiting_for_cv)
                await msg.edit_text(
                    f"✅ Позиция: <b>{data.get('title')}</b>\n\n"
                    f"📄 <b>Шаг 2 из 2: Резюме</b>\n"
                    f"Отправьте ваше резюме в формате <b>PDF</b>."
                )
            else:
                err_data = await response.text()
                await msg.edit_text(f"❌ Ошибка сервера:\n<code>{err_data}</code>")


@dp.message(AppFlow.waiting_for_vacancy, F.text)
async def handle_vacancy_text(message: Message, state: FSMContext):
    """Обрабатывает текстовый ввод вакансии или ссылки."""
    form = aiohttp.FormData()
    form.add_field("text", message.text.strip())
    await _process_vacancy_upload(message, state, form)


@dp.message(AppFlow.waiting_for_vacancy, F.document)
async def handle_vacancy_doc(message: Message, state: FSMContext):
    """Обрабатывает загрузку файла с описанием вакансии."""
    file_in_memory = io.BytesIO()
    await bot.download(message.document, destination=file_in_memory)
    file_in_memory.seek(0)
    form = aiohttp.FormData()
    form.add_field('file', file_in_memory, filename=message.document.file_name)
    await _process_vacancy_upload(message, state, form)


@dp.message(AppFlow.waiting_for_cv, F.document)
async def process_cv_document(message: Message, state: FSMContext):
    """Обрабатывает загрузку PDF-документа с резюме кандидата."""
    if not message.document.file_name.lower().endswith('.pdf'):
        await message.answer("⚠️ Только формат PDF.")
        return

    msg = await message.answer("⏳ Сохраняю резюме...")

    user_data = await state.get_data()
    user_id = user_data.get("user_id")

    if not user_id:
        user_id = await get_or_create_user(message.from_user.id)
        await state.update_data(user_id=user_id)

    file_in_memory = io.BytesIO()
    await bot.download(message.document, destination=file_in_memory)
    file_in_memory.seek(0)

    form = aiohttp.FormData()
    form.add_field('file', file_in_memory, filename=message.document.file_name, content_type='application/pdf')

    async with aiohttp.ClientSession() as session:
        async with session.post(f"{API_URL}/cv/upload/{user_id}", data=form) as upload_resp:
            if upload_resp.status == 201:
                cv_data = await upload_resp.json()
                await state.update_data(cv_id=cv_data["id"])
                await state.set_state(AppFlow.idle)
                await msg.edit_text("✅ <b>Данные успешно загружены!</b> Выберите действие в меню.")

                has_session = bool(user_data.get("session_id"))
                await message.answer("Что делаем дальше?", reply_markup=get_main_menu(has_session, user_id=user_id))
            else:
                await msg.edit_text("❌ Ошибка загрузки резюме.")


@dp.message(F.text == "📊 Разбор резюме")
async def run_gap_analysis(message: Message, state: FSMContext):
    """Инициализирует запрос на проведение gap-анализа профиля (сравнение резюме и вакансии)."""
    user_data = await state.get_data()
    if not user_data.get("vacancy_id") or not user_data.get("cv_id"):
        await message.answer("⚠️ Сначала загрузите данные. Нажмите <b>🔄 Обновить данные</b>.")
        return

    msg = await message.answer("⏳ Ищу пробелы между вашим резюме и требованиями...")
    async with aiohttp.ClientSession() as session:
        url = f"{API_URL}/interviews/analyze-gaps/{user_data['cv_id']}/{user_data['vacancy_id']}"
        async with session.get(url) as resp:
            if resp.status == 200:
                data = await resp.json()
                safe_gap_text = html.escape(data['gap_text'])
                await msg.edit_text(f"📊 <b>Анализ вашего профиля:</b>\n\n<i>{safe_gap_text}</i>")
            else:
                err_text = await resp.text()
                await msg.edit_text(f"❌ Ошибка сервера:\n<code>{err_text}</code>")


@dp.message(F.text == "🎯 Мок-интервью")
async def start_interview(message: Message, state: FSMContext):
    """Инициализирует новую сессию технического собеседования."""
    user_data = await state.get_data()

    user_id = user_data.get("user_id")
    if not user_id:
        user_id = await get_or_create_user(message.from_user.id)
        await state.update_data(user_id=user_id)
        user_data["user_id"] = user_id

    if not user_data.get("vacancy_id") or not user_data.get("cv_id"):
        await message.answer("⚠️ Сначала загрузите данные. Нажмите <b>🔄 Обновить данные</b>.")
        return

    msg = await message.answer("⚙️ Генерирую первый вопрос, скрываю меню...", reply_markup=get_cancel_menu())
    payload = {
        "user_id": user_data["user_id"],
        "cv_id": user_data["cv_id"],
        "vacancy_id": user_data["vacancy_id"],
        "telegram_name": message.from_user.first_name or "Кандидат"
    }

    async with aiohttp.ClientSession() as session:
        async with session.post(f"{API_URL}/interviews/start", json=payload) as resp:
            if resp.status == 201:
                data = await resp.json()
                await state.update_data(
                    session_id=data["id"],
                    last_question=data["first_question"]["question_text"]
                )
                await state.set_state(AppFlow.interview_in_progress)
                await msg.delete()
                await message.answer(
                    f"🟢 <b>Собеседование началось!</b>\n\n<b>Вопрос:</b>\n{data['first_question']['question_text']}",
                    reply_markup=get_interview_inline_kb()
                )
            else:
                await msg.edit_text("❌ Ошибка старта.")


@dp.message(F.text == "▶️ Продолжить интервью")
async def resume_interview(message: Message, state: FSMContext):
    """Возобновляет ранее приостановленную сессию собеседования."""
    user_data = await state.get_data()
    if not user_data.get("session_id"):
        await message.answer("У вас нет активных собеседований.")
        return

    await state.set_state(AppFlow.interview_in_progress)
    last_q = user_data.get("last_question", "Жду ваш ответ на предыдущий вопрос.")
    await message.answer(
        f"▶️ <b>Продолжаем собеседование.</b>\n\n<b>Напоминаю вопрос:</b>\n{last_q}",
        reply_markup=get_interview_inline_kb()
    )


async def _send_interview_answer(message: Message, state: FSMContext, answer_text: str):
    """
    Внутренняя функция для отправки ответа кандидата на оценку ИИ и генерации следующего вопроса.

    Args:
        message (Message): Объект сообщения Telegram.
        state (FSMContext): Текущий контекст конечного автомата.
        answer_text (str): Текст ответа кандидата.
    """
    user_data = await state.get_data()
    await bot.send_chat_action(chat_id=message.chat.id, action="typing")

    async with aiohttp.ClientSession() as session:
        url = f"{API_URL}/interviews/{user_data['session_id']}/answer"
        async with session.post(url, json={"user_answer_text": answer_text}) as resp:
            if resp.status == 200:
                data = await resp.json()

                parts = [f"⭐️ <b>Оценка:</b> {data['ai_score']}/5", f"📝 <b>Разбор:</b> <i>{data['feedback']}</i>"]
                if data.get("ideal_answer"):
                    parts.append(f"\n💡 <b>Как нужно было ответить:</b>\n{data['ideal_answer']}")
                parts.append(f"\n❓ <b>Следующий вопрос:</b>\n{data['next_question_text']}")

                final_text = "\n\n".join(parts)

                if data["is_finished"]:
                    await state.update_data(session_id=None, last_question=None)
                    await state.set_state(AppFlow.idle)
                    await message.answer(
                        final_text + "\n\n🏁 <b>Интервью успешно завершено!</b>",
                        reply_markup=get_main_menu(user_id=user_data.get("user_id"))
                    )
                else:
                    await state.update_data(last_question=data['next_question_text'])
                    await message.answer(final_text, reply_markup=get_interview_inline_kb())
            else:
                await message.answer("❌ Ошибка обработки ответа.")


@dp.message(AppFlow.interview_in_progress, F.text)
async def catch_interview_text(message: Message, state: FSMContext):
    """Перехватывает текстовые ответы пользователя во время активной сессии собеседования."""
    if message.text == "🔙 В главное меню":
        await back_to_main(message, state)
        return
    await _send_interview_answer(message, state, message.text.strip())


@dp.callback_query(F.data == "answer_dont_know", AppFlow.interview_in_progress)
async def handle_dont_know(callback: CallbackQuery, state: FSMContext):
    """Обрабатывает нажатие инлайн-кнопки 'Не знаю ответа'."""
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer("<i>Вы ответили: Не знаю 🤷‍♂️</i>")
    await _send_interview_answer(callback.message, state, "Я не знаю ответа на этот вопрос, объясните пожалуйста.")
    await callback.answer()


@dp.callback_query(F.data == "pause_interview", AppFlow.interview_in_progress)
async def handle_pause(callback: CallbackQuery, state: FSMContext):
    """Обрабатывает нажатие инлайн-кнопки паузы, сохраняя текущий прогресс."""
    await callback.message.edit_reply_markup(reply_markup=None)
    user_data = await state.get_data()
    await state.set_state(AppFlow.idle)
    await callback.message.answer(
        "⏸ <b>Собеседование поставлено на паузу.</b>\nВы можете вернуться к нему в любой момент.",
        reply_markup=get_main_menu(has_active_session=True, user_id=user_data.get("user_id"))
    )
    await callback.answer()


@dp.message(F.web_app_data)
async def handle_web_app_data(message: Message, state: FSMContext):
    """
    Обрабатывает данные, полученные от Telegram Web App (формы генерации резюме).
    Извлекает S3-ключ сгенерированного PDF, скачивает его и отправляет пользователю.
    """
    await bot.send_chat_action(chat_id=message.chat.id, action="upload_document")

    try:
        data = json.loads(message.web_app_data.data)

        if data.get("status") == "success":
            s3_key = data.get("s3_key")
            file_url = f"http://127.0.0.1:9000/cv-uploads/{s3_key}"

            async with aiohttp.ClientSession() as session:
                async with session.get(file_url) as resp:
                    if resp.status == 200:
                        pdf_bytes = await resp.read()
                        document = BufferedInputFile(pdf_bytes, filename="My_Resume.pdf")

                        await message.answer_document(
                            document=document,
                            caption=(
                                "✅ <b>Ваше резюме успешно сгенерировано!</b>\n\n"
                                "Файл сохранён в базе, теперь можно переходить к разбору "
                                "или запускать мок-интервью."
                            ),
                            parse_mode="HTML"
                        )
                    else:
                        error_text = await resp.text()
                        print(f"MinIO Download Error: {resp.status} - {error_text}")
                        await message.answer(f"❌ Резюме создано, но бот не смог скачать его (Ошибка {resp.status}).")
        else:
            await message.answer("❌ Ошибка при генерации резюме.")

    except Exception as e:
        await message.answer(f"❌ Ошибка обработки данных: {e}")


async def main():
    """Точка входа приложения. Запускает процесс поллинга Telegram-бота."""
    print("Бот запущен. Интерфейс и контекст FSM активированы.")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())