import os
import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Optional
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from passlib.context import CryptContext

from .config import SECRET_KEY, ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES, ECC_CURVE

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Hash password using bcrypt"""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against hash"""
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create access token (simplified - in production use PyJWT)"""
    return secrets.token_urlsafe(32)


def compute_pdf_hash(pdf_bytes: bytes) -> str:
    """Compute SHA-256 hash of PDF file"""
    return hashlib.sha256(pdf_bytes).hexdigest()
