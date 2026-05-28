from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime


class UserRegister(BaseModel):
    username: str
    password: str


class UserLogin(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    status: str
    token: str
    user_id: int
    username: str


class MessageSend(BaseModel):
    recipient_username: str
    comment: Optional[str] = ""


class MessageInfo(BaseModel):
    id: int
    sender_username: str
    timestamp: datetime
    comment: Optional[str]
    filename: str


class VerifyRequest(BaseModel):
    original_pdf_hash: Optional[str] = None


class VerifyResponse(BaseModel):
    verified: bool
    signature_valid: Optional[bool] = None
    sender: Optional[str] = None
    timestamp: Optional[datetime] = None
    comment: Optional[str] = None
    expected_filename: Optional[str] = None
    file_integrity: Optional[str] = None
    reason: Optional[str] = None
    warning: Optional[str] = None


class ServiceStatus(BaseModel):
    service: str
    users_count: int
    messages_count: int
    ecc_curve: str
    stego_method: str
    pdf_encryption: str
    max_payload_kb: int
