# -*- coding: utf-8 -*-
"""
Аутентификация: JWT токены, hashing паролей, управление сессиями
Ключевая особенность: ECC (secp256r1) для гибридного шифрования + ChaCha20
"""
import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Optional

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.config import get_settings
from app.models import User, Session
from app.schemas import UserRegister

settings = get_settings()


def hash_password(password: str) -> bytes:
    """Хеширует пароль с помощью SHA-256"""
    return hashlib.sha256(password.encode('utf-8')).digest()


def verify_password(password: str, password_hash: bytes) -> bool:
    """Проверяет соответствие пароля хешу"""
    return hash_password(password) == password_hash


def generate_ecc_keypair():
    """Генерирует пару ключей ECC"""
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = private_key.public_key()
    return private_key, public_key


def serialize_public_key(public_key) -> str:
    """Сериализует публичный ключ в PEM формат"""
    return public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode('utf-8')


def deserialize_public_key(pem_data: str):
    """Десериализует публичный ключ из PEM формата"""
    return serialization.load_pem_public_key(pem_data.encode('utf-8'))


async def create_user(db: AsyncSession, user_data: UserRegister) -> Optional[User]:
    """Создаёт нового пользователя"""
    # Проверяем существование
    result = await db.execute(select(User).where(User.user_id == user_data.user_id))
    existing_user = result.scalar_one_or_none()
    
    if existing_user:
        return None
    
    # Генерируем ключи ECC
    priv_key, pub_key = generate_ecc_keypair()
    
    # Создаём пользователя
    user = User(
        user_id=user_data.user_id,
        password_hash=hash_password(user_data.password),
        public_key_pem=serialize_public_key(pub_key)
    )
    
    db.add(user)
    await db.flush()  # Чтобы получить ID
    
    return user


async def authenticate_user(db: AsyncSession, user_id: str, password: str) -> Optional[User]:
    """Аутентифицирует пользователя"""
    result = await db.execute(select(User).where(User.user_id == user_id))
    user = result.scalar_one_or_none()
    
    if not user:
        return None
    
    if not verify_password(password, user.password_hash):
        return None
    
    return user


async def create_session(db: AsyncSession, user: User) -> Session:
    """Создаёт новую сессию для пользователя"""
    token = secrets.token_urlsafe(32)
    expires_at = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    session = Session(
        user_id=user.id,
        token=token,
        expires_at=expires_at
    )
    
    db.add(session)
    await db.flush()
    
    return session


async def get_session_by_token(db: AsyncSession, token: str) -> Optional[Session]:
    """Получает сессию по токену"""
    result = await db.execute(
        select(Session)
        .where(Session.token == token)
        .where(Session.expires_at > datetime.utcnow())
    )
    return result.scalar_one_or_none()


async def get_user_by_id(db: AsyncSession, user_id: int) -> Optional[User]:
    """Получает пользователя по ID"""
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def get_user_by_user_id(db: AsyncSession, user_id: str) -> Optional[User]:
    """Получает пользователя по строковому идентификатору"""
    result = await db.execute(select(User).where(User.user_id == user_id))
    return result.scalar_one_or_none()
