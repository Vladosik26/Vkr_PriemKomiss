# -*- coding: utf-8 -*-
"""
Настройки приложения из переменных окружения
"""
import os
from functools import lru_cache
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Настройки приложения"""
    
    # Приложение
    APP_NAME: str = "PDF Crypto-Stego Service"
    APP_VERSION: str = "2.1"
    DEBUG: bool = False
    
    # База данных
    DATABASE_URL: str = "sqlite+aiosqlite:///./crypto_stego.db"
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_DB: str = "crypto_stego"
    POSTGRES_HOST: str = "db"
    POSTGRES_PORT: str = "5432"
    
    # Секретные ключи
    SECRET_KEY: str = "change-me-in-production-min-32-chars!"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 часа
    
    # ECC кривая для гибридного шифрования
    ECC_CURVE: str = "secp256r1"  # secp256r1, secp384r1, secp521r1
    
    # Криптография
    NONCE_SIZE: int = 16  # 128 бит для ChaCha20
    MAX_PAYLOAD_SIZE: int = 500000  # Максимальный размер полезных данных для стеганографии
    
    # Файловое хранилище
    STORAGE_TYPE: str = "local"  # local или s3
    STORAGE_PATH: str = "./storage"
    S3_BUCKET: str = ""
    S3_ENDPOINT: str = ""
    S3_ACCESS_KEY: str = ""
    S3_SECRET_KEY: str = ""
    
    # PDF настройки
    PDF_DPI: int = 300
    
    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    """Получить кэшированные настройки"""
    return Settings()
