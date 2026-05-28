# -*- coding: utf-8 -*-
"""
Pydantic схемы для валидации данных API
"""
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, Field


# ==================== AUTH ====================

class UserRegister(BaseModel):
    """Регистрация пользователя"""
    user_id: str = Field(..., min_length=3, max_length=100, description="Имя пользователя")
    password: str = Field(..., min_length=6, max_length=128, description="Пароль")


class UserLogin(BaseModel):
    """Вход пользователя"""
    user_id: str = Field(..., description="Имя пользователя")
    password: str = Field(..., description="Пароль")


class TokenResponse(BaseModel):
    """Ответ с токеном"""
    status: str
    token: str
    user_id: str


class StatusResponse(BaseModel):
    """Статус сервиса"""
    service: str
    users: int
    messages: int
    ecc_curve: str
    stego_method: str
    pdf_encryption: str
    max_payload_kb: int


# ==================== MESSAGES ====================

class MessageSend(BaseModel):
    """Отправка сообщения"""
    recipient: str = Field(..., description="Имя получателя")
    comment: Optional[str] = Field("", max_length=1000, description="Комментарий")


class MessageInfo(BaseModel):
    """Информация о сообщении"""
    id: int
    sender_id: int
    recipient_id: int
    filename: str
    comment: Optional[str]
    timestamp: datetime
    original_hash: str


class MessageListResponse(BaseModel):
    """Список сообщений"""
    messages: List[MessageInfo]


class VerificationResult(BaseModel):
    """Результат проверки"""
    verified: bool
    signature_valid: Optional[bool] = None
    sender: Optional[str] = None
    timestamp: Optional[datetime] = None
    comment: Optional[str] = None
    expected_filename: Optional[str] = None
    file_integrity: Optional[str] = None
    reason: Optional[str] = None
    warning: Optional[str] = None
