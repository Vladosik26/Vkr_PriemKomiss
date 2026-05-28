import os
from dotenv import load_dotenv

load_dotenv()

# Server settings
HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", 8000))
DEBUG = os.getenv("DEBUG", "False").lower() == "true"

# Database - use SQLite for testing
TEST_MODE = os.getenv("TEST_MODE", "False").lower() == "true"
if TEST_MODE:
    DATABASE_URL = "sqlite:///./test.db"
else:
    DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/stego_db")

# JWT settings
SECRET_KEY = os.getenv("SECRET_KEY", "your-secret-key-change-in-production")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 30))

# Cryptography
ECC_CURVE = os.getenv("ECC_CURVE", "secp256r1")
PDF_DPI = int(os.getenv("PDF_DPI", 300))
MAX_PAYLOAD_SIZE = int(os.getenv("MAX_PAYLOAD_SIZE", 500000))
NONCE_SIZE = int(os.getenv("NONCE_SIZE", 16))

# Passport data encryption key (AES-256) - CHANGE IN PRODUCTION!
PASSPORT_ENCRYPTION_KEY = os.getenv("PASSPORT_ENCRYPTION_KEY", "change-this-key-in-production-min-32-chars!")

# Storage
STORAGE_TYPE = os.getenv("STORAGE_TYPE", "disk")  # disk or s3
STORAGE_PATH = os.getenv("STORAGE_PATH", "./storage")
S3_BUCKET = os.getenv("S3_BUCKET", "")
S3_ACCESS_KEY = os.getenv("S3_ACCESS_KEY", "")
S3_SECRET_KEY = os.getenv("S3_SECRET_KEY", "")
S3_ENDPOINT = os.getenv("S3_ENDPOINT", "")

# Data retention policy (days)
PASSPORT_DATA_RETENTION_DAYS = int(os.getenv("PASSPORT_DATA_RETENTION_DAYS", "730"))  # 2 years default
