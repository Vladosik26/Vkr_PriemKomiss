from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, LargeBinary, Boolean, Enum
from sqlalchemy.orm import relationship
from datetime import datetime
import enum
from .database import Base


class UserStatus(enum.Enum):
    pending = "pending"  # Ожидает подтверждения администратором
    active = "active"    # Активен
    blocked = "blocked"  # Заблокирован


class ConsentVersion(enum.Enum):
    v1 = "v1"  # Версия согласия на обработку ПДн


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    
    # Personal information
    surname = Column(String(100), nullable=False, index=True)
    first_name = Column(String(100), nullable=False)
    patronymic = Column(String(100), nullable=True)
    
    # Passport data (encrypted with AES-256)
    passport_series_encrypted = Column(LargeBinary, nullable=False)
    passport_number_encrypted = Column(LargeBinary, nullable=False)
    
    # Authentication
    password_hash = Column(LargeBinary, nullable=False)
    
    # Account status
    status = Column(String(20), default=UserStatus.pending.value, nullable=False)
    admin_comment = Column(String(500), nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    confirmed_at = Column(DateTime, nullable=True)
    confirmed_by_admin_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    
    # Relationships
    consents = relationship("ConsentRecord", back_populates="user", cascade="all, delete-orphan")
    uploaded_documents = relationship("Document", back_populates="user", cascade="all, delete-orphan")
    
    # Admin relationship (for who confirmed)
    confirmed_by_admin = relationship("User", remote_side=[id], foreign_keys=[confirmed_by_admin_id])


class Session(Base):
    __tablename__ = "sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    token = Column(String(100), unique=True, index=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=False)
    
    user = relationship("User", backref="sessions")


class ConsentRecord(Base):
    """Запись о согласии на обработку персональных данных (152-ФЗ)"""
    __tablename__ = "consent_records"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Version of consent document
    consent_version = Column(String(10), default=ConsentVersion.v1.value, nullable=False)
    
    # Consent status
    is_active = Column(Boolean, default=True, nullable=False, index=True)
    
    # Timestamps
    granted_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    revoked_at = Column(DateTime, nullable=True)
    
    # IP address and user agent for audit
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(500), nullable=True)
    
    # Relationship
    user = relationship("User", back_populates="consents")


class Document(Base):
    """Документы (PDF файлы), загруженные пользователем"""
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # File info
    original_filename = Column(String(255), nullable=False)
    stored_filename = Column(String(255), nullable=False)  # UUID-based name
    file_size = Column(Integer, nullable=False)
    mime_type = Column(String(100), default="application/pdf")
    sha256_hash = Column(String(64), nullable=False, index=True)
    
    # Upload info
    uploaded_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    comment = Column(String(500), nullable=True)
    
    # Relationship
    user = relationship("User", back_populates="uploaded_documents")
