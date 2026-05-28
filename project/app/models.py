# -*- coding: utf-8 -*-
"""
SQLAlchemy модели базы данных
"""
import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, LargeBinary, Boolean, Enum
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class UserStatus(enum.Enum):
    """Статусы пользователя"""
    PENDING = "pending"  # Ожидает подтверждения администратором
    ACTIVE = "active"    # Активен
    BLOCKED = "blocked"  # Заблокирован


class User(Base):
    """Пользователь системы"""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String(100), unique=True, index=True, nullable=False)
    password_hash = Column(LargeBinary(32), nullable=False)
    public_key_pem = Column(Text, nullable=False)  # ECC публичный ключ в PEM формате
    
    # Персональные данные
    last_name = Column(String(100), nullable=False)  # Фамилия
    first_name = Column(String(100), nullable=False)  # Имя
    middle_name = Column(String(100), nullable=True)  # Отчество
    
    # Паспортные данные (зашифрованные)
    passport_series_encrypted = Column(LargeBinary(16), nullable=False)  # Серия паспорта (AES-256)
    passport_number_encrypted = Column(LargeBinary(16), nullable=False)  # Номер паспорта (AES-256)
    
    # Статус пользователя
    status = Column(Enum(UserStatus), default=UserStatus.PENDING, nullable=False)
    
    # Флаг администратора
    is_admin = Column(Boolean, default=False, nullable=False)
    
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)
    
    # Связи
    sent_messages = relationship("Message", foreign_keys="Message.sender_id", back_populates="sender")
    received_messages = relationship("Message", foreign_keys="Message.recipient_id", back_populates="recipient")
    sessions = relationship("Session", back_populates="user")
    consents = relationship("ConsentRecord", back_populates="user", cascade="all, delete-orphan")
    documents = relationship("Document", back_populates="user", cascade="all, delete-orphan")


class Message(Base):
    """Сообщение с зашифрованным PDF и стего-сертификатом"""
    __tablename__ = "messages"
    
    id = Column(Integer, primary_key=True, index=True)
    sender_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    recipient_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Зашифрованный PDF (хранится как бинарные данные или путь к файлу)
    encrypted_pdf_data = Column(LargeBinary, nullable=True)  # Если храним в БД
    encrypted_pdf_path = Column(String(500), nullable=True)  # Если храним в файле/S3
    
    # Стего-изображение с метаданными
    certificate_data = Column(LargeBinary, nullable=False)
    certificate_path = Column(String(500), nullable=True)
    
    # Метаданные
    original_hash = Column(String(64), index=True, nullable=False)  # SHA-256 хеш оригинального PDF
    filename = Column(String(255), nullable=False)
    comment = Column(Text, nullable=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)
    
    # Статус прочтения
    is_read = Column(Boolean, default=False)
    
    # Связи
    sender = relationship("User", foreign_keys=[sender_id], back_populates="sent_messages")
    recipient = relationship("User", foreign_keys=[recipient_id], back_populates="received_messages")


class ConsentRecord(Base):
    """Запись о согласии на обработку персональных данных (152-ФЗ)"""
    __tablename__ = "consent_records"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Версия документа согласия
    consent_version = Column(String(20), nullable=False, default="1.0")
    
    # Дата и время предоставления согласия
    granted_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)
    
    # Дата и время отзыва согласия (если отозвано)
    revoked_at = Column(DateTime, nullable=True)
    
    # IP-адрес и User-Agent при предоставлении согласия
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(Text, nullable=True)
    
    # Текст согласия (снимок на момент предоставления)
    consent_text = Column(Text, nullable=False)
    
    # Статус согласия
    is_active = Column(Boolean, default=True, nullable=False)
    
    # Связь
    user = relationship("User", back_populates="consents")


class Document(Base):
    """Документ (PDF файл), загруженный пользователем"""
    __tablename__ = "documents"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Информация о файле
    original_filename = Column(String(255), nullable=False)
    stored_filename = Column(String(255), nullable=False)  # UUID имя файла
    file_path = Column(String(500), nullable=False)
    file_size = Column(Integer, nullable=False)
    file_hash = Column(String(64), nullable=False)  # SHA-256 хеш
    
    # Дата загрузки
    uploaded_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)
    
    # Связь
    user = relationship("User", back_populates="documents")


class Session(Base):
    """Сессия пользователя (токены)"""
    __tablename__ = "sessions"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    token = Column(String(255), unique=True, index=True, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    
    # Связь
    user = relationship("User", back_populates="sessions")
