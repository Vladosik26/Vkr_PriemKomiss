# -*- coding: utf-8 -*-
"""
API эндпоинты для авторизации и управления пользователями
"""
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas import UserRegister, UserLogin, TokenResponse, StatusResponse
from app.auth import (
    create_user,
    authenticate_user,
    create_session,
    get_session_by_token,
    get_user_by_id,
    get_user_by_user_id,
    deserialize_public_key
)
from app.config import get_settings

settings = get_settings()
router = APIRouter(prefix="/api", tags=["auth"])

security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db)
) -> dict:
    """Получает текущего авторизованного пользователя"""
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Требуется авторизация",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    token = credentials.credentials
    session = await get_session_by_token(db, token)
    
    if not session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Недействительная или истёкшая сессия",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    user = await get_user_by_id(db, session.user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Пользователь не найден",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    return {
        "id": user.id,
        "user_id": user.user_id,
        "public_key": deserialize_public_key(user.public_key_pem)
    }


@router.post("/register", response_model=dict)
async def register(user_data: UserRegister, db: AsyncSession = Depends(get_db)):
    """Регистрация нового пользователя"""
    user = await create_user(db, user_data)
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Пользователь с таким именем уже зарегистрирован"
        )
    
    return {
        "status": "success",
        "message": f"Пользователь {user.user_id} зарегистрирован",
        "user_id": user.user_id
    }


@router.post("/login", response_model=TokenResponse)
async def login(login_data: UserLogin, db: AsyncSession = Depends(get_db)):
    """Вход пользователя"""
    user = await authenticate_user(db, login_data.user_id, login_data.password)
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверное имя пользователя или пароль"
        )
    
    session = await create_session(db, user)
    
    return {
        "status": "success",
        "token": session.token,
        "user_id": user.user_id
    }


@router.get("/me")
async def get_me(current_user: dict = Depends(get_current_user)):
    """Получить информацию о текущем пользователе"""
    return {
        "user_id": current_user["user_id"],
        "id": current_user["id"]
    }


@router.get("/status", response_model=StatusResponse)
async def get_status(db: AsyncSession = Depends(get_db)):
    """Статус сервиса"""
    from app.models import User, Message
    
    # Подсчитываем пользователей и сообщения
    from sqlalchemy import select, func
    
    users_count = await db.execute(select(func.count(User.id)))
    users_count = users_count.scalar()
    
    messages_count = await db.execute(select(func.count(Message.id)))
    messages_count = messages_count.scalar()
    
    return {
        "service": f"{settings.APP_NAME} v{settings.APP_VERSION}",
        "users": users_count,
        "messages": messages_count,
        "ecc_curve": settings.ECC_CURVE,
        "stego_method": "LSB-RGB",
        "pdf_encryption": "ECC + ChaCha20 (гибридное)",
        "max_payload_kb": settings.MAX_PAYLOAD_SIZE // 1024
    }
