# -*- coding: utf-8 -*-
"""
SQLAlchemy модели базы данных
"""
import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, LargeBinary, Boolean
from sqlalchemy.orm import relationship

from app.database import Base


class User(Base):
    """Пользователь системы"""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String(100), unique=True, index=True, nullable=False)
    password_hash = Column(LargeBinary(32), nullable=False)
    public_key_pem = Column(Text, nullable=False)  # ECC публичный ключ в PEM формате
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    
    # Связи
    sent_messages = relationship("Message", foreign_keys="Message.sender_id", back_populates="sender")
    received_messages = relationship("Message", foreign_keys="Message.recipient_id", back_populates="recipient")
    sessions = relationship("Session", back_populates="user")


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
