"""
Модуль API для управления профилями пользователей.

Реализует эндпоинты для регистрации новых пользователей на основе их
идентификаторов из Telegram и получения информации об их профилях.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from src.core.database import get_db_session
from src.models.user import User
from src.schemas.user import UserCreate, UserResponse

router = APIRouter(prefix="/users", tags=["Users"])


@router.post(
    "/",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Регистрация пользователя",
    description="Создает новую запись профиля пользователя на основе его внешнего идентификатора."
)
async def create_user(
        user_in: UserCreate,
        db: AsyncSession = Depends(get_db_session)
) -> User:
    """
    Обрабатывает запрос на создание нового пользователя в системе.

    При попытке регистрации проверяет уникальность внешнего идентификатора
    (Telegram ID), чтобы избежать дублирования профилей.

    Args:
        user_in (UserCreate): DTO с данными для регистрации (Telegram ID и имя).
        db (AsyncSession): Асинхронная сессия подключения к базе данных.

    Returns:
        User: ORM-объект созданного пользователя с присвоенным внутренним UUID.

    Raises:
        HTTPException (400): Если пользователь с указанным Telegram ID уже зарегистрирован.
    """
    query = select(User).where(User.tg_id == user_in.tg_id)
    result = await db.execute(query)

    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Пользователь с таким Telegram ID уже существует."
        )

    new_user = User(tg_id=user_in.tg_id, username=user_in.username)
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)

    return new_user


@router.get(
    "/{tg_id}",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Получение профиля",
    description="Возвращает данные пользователя по его уникальному идентификатору Telegram."
)
async def get_user_by_tg_id(
        tg_id: int,
        db: AsyncSession = Depends(get_db_session)
) -> User:
    """
    Выполняет поиск профиля пользователя в базе данных по внешнему идентификатору.

    Args:
        tg_id (int): Уникальный числовой идентификатор пользователя в мессенджере Telegram.
        db (AsyncSession): Асинхронная сессия подключения к базе данных.

    Returns:
        User: ORM-объект найденного профиля пользователя.

    Raises:
        HTTPException (404): Если пользователь с указанным идентификатором не найден.
    """
    query = select(User).where(User.tg_id == tg_id)
    result = await db.execute(query)
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Пользователь не найден."
        )

    return user