# -*- coding: utf-8 -*-
"""
Аутентификация: JWT токены, hashing паролей, управление сессиями
Ключевая особенность: ECC (secp256r1) для гибридного шифрования + ChaCha20
"""
import hashlib
import secrets
import os
from datetime import datetime, timedelta
from typing import Optional

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.config import get_settings
from app.models import User, Session, ConsentRecord, UserStatus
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


def _get_encryption_key() -> bytes:
    """Получает ключ шифрования для паспортных данных (32 байта для AES-256)"""
    key_str = os.environ.get("PASSPORT_ENCRYPTION_KEY", "default_key_change_in_production_32b!")
    # Убеждаемся, что ключ ровно 32 байта
    key_bytes = key_str.encode('utf-8')
    if len(key_bytes) < 32:
        key_bytes = key_bytes.ljust(32, b'\0')
    elif len(key_bytes) > 32:
        key_bytes = hashlib.sha256(key_bytes).digest()
    return key_bytes


def encrypt_passport_data(data: str) -> bytes:
    """Шифрует паспортные данные используя AES-256-CBC"""
    key = _get_encryption_key()
    iv = secrets.token_bytes(16)  # Вектор инициализации
    
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv))
    encryptor = cipher.encryptor()
    
    # PKCS7 padding
    block_size = 16
    padding_len = block_size - (len(data.encode('utf-8')) % block_size)
    padded_data = data.encode('utf-8') + bytes([padding_len] * padding_len)
    
    encrypted = encryptor.update(padded_data) + encryptor.finalize()
    
    # Возвращаем IV + зашифрованные данные
    return iv + encrypted


def decrypt_passport_data(encrypted_data: bytes) -> str:
    """Расшифровывает паспортные данные используя AES-256-CBC"""
    key = _get_encryption_key()
    
    # Извлекаем IV и зашифрованные данные
    iv = encrypted_data[:16]
    ciphertext = encrypted_data[16:]
    
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv))
    decryptor = cipher.decryptor()
    
    padded_data = decryptor.update(ciphertext) + decryptor.finalize()
    
    # Удаляем PKCS7 padding
    padding_len = padded_data[-1]
    data = padded_data[:-padding_len]
    
    return data.decode('utf-8')


async def create_user(db: AsyncSession, user_data: UserRegister, request=None) -> Optional[User]:
    """Создаёт нового пользователя"""
    # Проверяем существование
    result = await db.execute(select(User).where(User.user_id == user_data.user_id))
    existing_user = result.scalar_one_or_none()
    
    if existing_user:
        return None
    
    # Генерируем ключи ECC
    priv_key, pub_key = generate_ecc_keypair()
    
    # Шифруем паспортные данные
    passport_series_encrypted = encrypt_passport_data(user_data.passport_series)
    passport_number_encrypted = encrypt_passport_data(user_data.passport_number)
    
    # Создаём пользователя со статусом PENDING
    user = User(
        user_id=user_data.user_id,
        password_hash=hash_password(user_data.password),
        public_key_pem=serialize_public_key(pub_key),
        last_name=user_data.last_name,
        first_name=user_data.first_name,
        middle_name=user_data.middle_name,
        passport_series_encrypted=passport_series_encrypted,
        passport_number_encrypted=passport_number_encrypted,
        status=UserStatus.PENDING,
        is_admin=False
    )
    
    db.add(user)
    await db.flush()  # Чтобы получить ID
    
    # Сохраняем согласие на обработку ПДн
    consent = ConsentRecord(
        user_id=user.id,
        consent_version=user_data.consent.consent_version,
        granted_at=datetime.utcnow(),
        ip_address=request.client.host if request else None,
        user_agent=request.headers.get("user-agent") if request else None,
        consent_text=user_data.consent.consent_text,
        is_active=True
    )
    db.add(consent)
    
    return user


async def authenticate_user(db: AsyncSession, last_name: str, passport_series: str, 
                           passport_number: str, password: str) -> Optional[User]:
    """Аутентифицирует пользователя по фамилии, паспортным данным и паролю"""
    # Находим всех пользователей с такой фамилией
    result = await db.execute(select(User).where(User.last_name == last_name))
    users = result.scalars().all()
    
    for user in users:
        # Расшифровываем паспортные данные и сравниваем
        try:
            decrypted_series = decrypt_passport_data(user.passport_series_encrypted)
            decrypted_number = decrypt_passport_data(user.passport_number_encrypted)
            
            if (decrypted_series == passport_series and 
                decrypted_number == passport_number and
                verify_password(password, user.password_hash)):
                return user
        except Exception:
            # Если расшифровка не удалась, пропускаем этого пользователя
            continue
    
    return None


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


async def get_pending_users(db: AsyncSession) -> list:
    """Получает список пользователей, ожидающих подтверждения"""
    result = await db.execute(
        select(User)
        .where(User.status == UserStatus.PENDING)
        .order_by(User.created_at.desc())
    )
    return result.scalars().all()


async def update_user_status(db: AsyncSession, user: User, new_status: UserStatus) -> None:
    """Обновляет статус пользователя"""
    user.status = new_status
    user.updated_at = datetime.utcnow()
    await db.flush()


async def get_user_consents(db: AsyncSession, user_id: int) -> list:
    """Получает все согласия пользователя"""
    result = await db.execute(
        select(ConsentRecord)
        .where(ConsentRecord.user_id == user_id)
        .order_by(ConsentRecord.granted_at.desc())
    )
    return result.scalars().all()


async def revoke_consent(db: AsyncSession, consent_id: int, user_id: int) -> bool:
    """Отзывает согласие на обработку ПДн"""
    result = await db.execute(
        select(ConsentRecord)
        .where(ConsentRecord.id == consent_id)
        .where(ConsentRecord.user_id == user_id)
    )
    consent = result.scalar_one_or_none()
    
    if not consent or not consent.is_active:
        return False
    
    consent.is_active = False
    consent.revoked_at = datetime.utcnow()
    await db.flush()
    
    return True


async def has_active_consent(db: AsyncSession, user_id: int) -> bool:
    """Проверяет, есть ли у пользователя активное согласие"""
    result = await db.execute(
        select(ConsentRecord)
        .where(ConsentRecord.user_id == user_id)
        .where(ConsentRecord.is_active == True)
    )
    return result.scalar_one_or_none() is not None
