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


def generate_ecc_keypair():
    """Generate ECC key pair for user"""
    curve = ec.SECP256R1() if ECC_CURVE == "secp256r1" else ec.SECP384R1()
    private_key = ec.generate_private_key(curve)
    public_key = private_key.public_key()
    
    # Serialize keys to PEM format
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()
    ).decode('utf-8')
    
    public_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode('utf-8')
    
    return private_pem, public_pem, private_key, public_key


def load_private_key_from_pem(pem_string: str):
    """Load private key from PEM string"""
    return serialization.load_pem_private_key(
        pem_string.encode('utf-8'),
        password=None,
    )


def load_public_key_from_pem(pem_string: str):
    """Load public key from PEM string"""
    return serialization.load_pem_public_key(pem_string.encode('utf-8'))


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create JWT access token (simplified - in production use PyJWT)"""
    # For now, using simple token storage in DB
    # In production, implement proper JWT with PyJWT
    return secrets.token_urlsafe(32)


def compute_pdf_hash(pdf_bytes: bytes) -> str:
    """Compute SHA-256 hash of PDF file"""
    return hashlib.sha256(pdf_bytes).hexdigest()


def sign_data(hash_bytes: bytes, private_key) -> bytes:
    """Sign data hash using ECDSA"""
    return private_key.sign(hash_bytes, ec.ECDSA(hashes.SHA256()))


def verify_signature(hash_bytes: bytes, signature: bytes, public_key) -> bool:
    """Verify ECDSA signature"""
    from cryptography.exceptions import InvalidSignature
    try:
        public_key.verify(signature, hash_bytes, ec.ECDSA(hashes.SHA256()))
        return True
    except InvalidSignature:
        return False
