from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime


class UserRegister(BaseModel):
    """Регистрация пользователя с персональными данными"""
    surname: str = Field(..., min_length=1, max_length=100, description="Фамилия")
    first_name: str = Field(..., min_length=1, max_length=100, description="Имя")
    patronymic: Optional[str] = Field(None, max_length=100, description="Отчество")
    passport_series: str = Field(..., min_length=4, max_length=4, description="Серия паспорта (4 цифры)")
    passport_number: str = Field(..., min_length=6, max_length=6, description="Номер паспорта (6 цифр)")
    password: str = Field(..., min_length=8, max_length=128, description="Пароль")
    consent_accepted: bool = Field(..., description="Согласие на обработку персональных данных")


class UserLogin(BaseModel):
    """Вход в систему"""
    surname: str = Field(..., description="Фамилия")
    passport_series: str = Field(..., description="Серия паспорта")
    passport_number: str = Field(..., description="Номер паспорта")
    password: str = Field(..., description="Пароль")


class TokenResponse(BaseModel):
    status: str
    token: str
    user_id: int
    full_name: str


class UserInfo(BaseModel):
    id: int
    surname: str
    first_name: str
    patronymic: Optional[str]
    status: str
    created_at: datetime
    confirmed_at: Optional[datetime]


class ConsentRecordSchema(BaseModel):
    id: int
    consent_version: str
    is_active: bool
    granted_at: datetime
    revoked_at: Optional[datetime]


class DocumentInfo(BaseModel):
    id: int
    original_filename: str
    file_size: int
    uploaded_at: datetime
    comment: Optional[str]
    sha256_hash: str


class AdminConfirmUser(BaseModel):
    admin_comment: Optional[str] = ""


class RevokeConsentRequest(BaseModel):
    password: str = Field(..., description="Пароль для подтверждения отзыва согласия")
