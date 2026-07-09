"""
Модуль Pydantic-схем для генерации PDF-версии резюме.

Определяет структуры данных (DTO), используемые для приема, строгой валидации
и типизации информации, поступающей из формы Telegram Web App, перед ее
передачей в шаблонизатор Jinja2 для финального рендеринга.
"""

from typing import List, Optional
from pydantic import BaseModel


class ExperienceItem(BaseModel):
    """
    Схема данных для описания отдельного места работы кандидата.

    Attributes:
        company (str): Название компании работодателя.
        position (str): Занимаемая должность.
        period (str): Период работы (например, 'Июнь 2024 - Настоящее время').
        description (Optional[str]): Описание ключевых обязанностей и достижений.
    """
    company: str
    position: str
    period: str
    description: Optional[str] = None


class EducationItem(BaseModel):
    """
    Схема данных для описания полученного образования.

    Attributes:
        institution (str): Название учебного заведения.
        faculty (str): Наименование факультета и/или специальности.
        year (str): Год окончания или период обучения.
    """
    institution: str
    faculty: str
    year: str


class CertificateItem(BaseModel):
    """
    Схема данных для описания дополнительных сертификатов и курсов.

    Attributes:
        year (str): Год получения сертификата или прохождения курса.
        name (str): Название пройденной образовательной программы.
    """
    year: str
    name: str


class LanguageItem(BaseModel):
    """
    Схема данных для описания уровня владения иностранными языками.

    Attributes:
        name (str): Название языка (например, 'Английский').
        level (str): Степень владения (например, 'B2 - Средний продвинутый').
    """
    name: str
    level: str


class CVGenerateRequest(BaseModel):
    """
    Основная агрегирующая схема (DTO) запроса на генерацию резюме.

    Содержит всю собранную через пользовательский интерфейс (TWA) персональную
    и профессиональную информацию, необходимую для формирования финального документа.

    Attributes:
        full_name (str): Полное имя (ФИО) кандидата.
        photo_base64 (Optional[str]): Фотография профиля, закодированная в строку Base64.
        gender (Optional[str]): Пол кандидата.
        birth_date_str (Optional[str]): Дата рождения в строковом формате.
        age_str (Optional[str]): Возраст кандидата (например, '21 год').
        citizenship (Optional[str]): Гражданство.
        relocation (Optional[str]): Готовность к переезду.
        phone (Optional[str]): Контактный номер телефона.
        email (Optional[str]): Адрес электронной почты.
        telegram (Optional[str]): Никнейм в мессенджере Telegram.
        preferred_contact (Optional[str]): Предпочтительный способ связи.
        desired_position (str): Желаемая целевая должность.
        salary_expectations (Optional[str]): Ожидаемый уровень дохода (сумма).
        currency (Optional[str]): Валюта ожидаемого дохода.
        employment_type (Optional[str]): Тип занятости (полная, частичная и т.д.).
        work_format (Optional[str]): Формат работы (удаленная, гибрид, офис).
        commute_time (Optional[str]): Желаемое максимальное время в пути до рабочего места.
        experience (List[ExperienceItem]): Коллекция записей об опыте работы.
        education (List[EducationItem]): Коллекция записей об образовании.
        certificates (List[CertificateItem]): Коллекция записей о сертификатах.
        languages (List[LanguageItem]): Коллекция записей о языках.
        skills (List[str]): Плоский список ключевых профессиональных навыков.
        driving_experience (Optional[str]): Информация о наличии водительских прав.
        about (Optional[str]): Блок 'О себе' в свободной форме.
    """
    # Персональная идентификационная информация
    full_name: str
    photo_base64: Optional[str] = None
    gender: Optional[str] = None
    birth_date_str: Optional[str] = None
    age_str: Optional[str] = None
    citizenship: Optional[str] = None
    relocation: Optional[str] = None

    # Контактные данные
    phone: Optional[str] = None
    email: Optional[str] = None
    telegram: Optional[str] = None
    preferred_contact: Optional[str] = None

    # Целевые карьерные ожидания
    desired_position: str
    salary_expectations: Optional[str] = None
    currency: Optional[str] = None
    employment_type: Optional[str] = None
    work_format: Optional[str] = None
    commute_time: Optional[str] = None

    # Реляционные блоки данных (опыт, образование, навыки)
    experience: List[ExperienceItem] = []
    education: List[EducationItem] = []
    certificates: List[CertificateItem] = []
    languages: List[LanguageItem] = []
    skills: List[str] = []

    # Дополнительная информация
    driving_experience: Optional[str] = None
    about: Optional[str] = None