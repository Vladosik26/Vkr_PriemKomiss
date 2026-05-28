# -*- coding: utf-8 -*-
"""
Pydantic схемы для валидации данных API
"""
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, Field


# ==================== AUTH ====================

class ConsentGrant(BaseModel):
    """Согласие на обработку персональных данных"""
    consent_text: str = Field(..., description="Текст согласия")
    consent_version: str = Field(default="1.0", description="Версия документа согласия")


class UserRegister(BaseModel):
    """Регистрация пользователя"""
    user_id: str = Field(..., min_length=3, max_length=100, description="Логин пользователя")
    password: str = Field(..., min_length=6, max_length=128, description="Пароль")
    
    # Персональные данные
    last_name: str = Field(..., min_length=1, max_length=100, description="Фамилия")
    first_name: str = Field(..., min_length=1, max_length=100, description="Имя")
    middle_name: Optional[str] = Field(None, max_length=100, description="Отчество")
    
    # Паспортные данные
    passport_series: str = Field(..., min_length=4, max_length=4, pattern=r"^\d{4}$", description="Серия паспорта (4 цифры)")
    passport_number: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$", description="Номер паспорта (6 цифр)")
    
    # Согласие на обработку ПДн
    consent: ConsentGrant = Field(..., description="Согласие на обработку персональных данных")


class UserLogin(BaseModel):
    """Вход пользователя"""
    # Для входа используется комбинация: фамилия + паспортные данные + пароль
    last_name: str = Field(..., description="Фамилия")
    passport_series: str = Field(..., description="Серия паспорта")
    passport_number: str = Field(..., description="Номер паспорта")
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


# ==================== CONSENT ====================

class ConsentRecordResponse(BaseModel):
    """Информация о записи согласия"""
    id: int
    consent_version: str
    granted_at: datetime
    revoked_at: Optional[datetime] = None
    ip_address: Optional[str] = None
    is_active: bool
    consent_text: str


class ConsentsListResponse(BaseModel):
    """Список записей о согласии"""
    consents: List[ConsentRecordResponse]


class ConsentRevokeRequest(BaseModel):
    """Запрос на отзыв согласия"""
    password: str = Field(..., description="Пароль для подтверждения отзыва")
    consent_id: int = Field(..., description="ID согласия для отзыва")


# ==================== DOCUMENTS ====================

class DocumentInfo(BaseModel):
    """Информация о документе"""
    id: int
    original_filename: str
    file_size: int
    file_hash: str
    uploaded_at: datetime


class DocumentsListResponse(BaseModel):
    """Список документов"""
    documents: List[DocumentInfo]


class DocumentUploadResponse(BaseModel):
    """Ответ после загрузки документа"""
    status: str
    message: str
    document: DocumentInfo


# ==================== ADMIN ====================

class UserInfoAdmin(BaseModel):
    """Информация о пользователе для администратора"""
    id: int
    user_id: str
    last_name: str
    first_name: str
    middle_name: Optional[str] = None
    status: str
    created_at: datetime
    has_active_consent: bool


class UsersPendingResponse(BaseModel):
    """Список пользователей, ожидающих подтверждения"""
    users: List[UserInfoAdmin]


class UserStatusUpdateResponse(BaseModel):
    """Ответ после изменения статуса пользователя"""
    status: str
    message: str
    user_id: str
    new_status: str
