# -*- coding: utf-8 -*-
"""
API эндпоинты для авторизации и управления пользователями
"""
from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas import (
    UserRegister, UserLogin, TokenResponse, StatusResponse,
    ConsentsListResponse, ConsentRevokeRequest, UserInfoAdmin,
    UsersPendingResponse, UserStatusUpdateResponse
)
from app.auth import (
    create_user,
    authenticate_user,
    create_session,
    get_session_by_token,
    get_user_by_id,
    get_user_by_user_id,
    deserialize_public_key,
    get_pending_users,
    update_user_status,
    get_user_consents,
    revoke_consent,
    has_active_consent,
    verify_password
)
from app.models import UserStatus, User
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
        "status": user.status.value,
        "is_admin": user.is_admin,
        "last_name": user.last_name,
        "first_name": user.first_name,
        "middle_name": user.middle_name
    }


async def get_current_admin_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db)
) -> dict:
    """Получает текущего администратора"""
    current_user = await get_current_user(credentials, db)
    
    user = await get_user_by_id(db, current_user["id"])
    if not user or not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Требуется права администратора"
        )
    
    return current_user


@router.post("/register", response_model=dict)
async def register(
    user_data: UserRegister, 
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """Регистрация нового пользователя"""
    user = await create_user(db, user_data, request)
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Пользователь с таким логином уже зарегистрирован"
        )
    
    return {
        "status": "success",
        "message": f"Пользователь {user.user_id} зарегистрирован. Ожидайте подтверждения администратором.",
        "user_id": user.user_id,
        "status": user.status.value
    }


@router.post("/login", response_model=TokenResponse)
async def login(login_data: UserLogin, db: AsyncSession = Depends(get_db)):
    """Вход пользователя по фамилии, паспортным данным и паролю"""
    user = await authenticate_user(
        db, 
        login_data.last_name, 
        login_data.passport_series, 
        login_data.passport_number, 
        login_data.password
    )
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверные учётные данные"
        )
    
    # Проверяем статус пользователя
    if user.status == UserStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Ваш аккаунт ещё не подтверждён администратором"
        )
    elif user.status == UserStatus.BLOCKED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Ваш аккаунт заблокирован"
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
    return current_user


@router.get("/consents", response_model=ConsentsListResponse)
async def get_consents(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Получить список согласий пользователя на обработку ПДн"""
    consents = await get_user_consents(db, current_user["id"])
    
    return {
        "consents": [
            {
                "id": c.id,
                "consent_version": c.consent_version,
                "granted_at": c.granted_at,
                "revoked_at": c.revoked_at,
                "ip_address": c.ip_address,
                "is_active": c.is_active,
                "consent_text": c.consent_text
            }
            for c in consents
        ]
    }


@router.post("/consent/revoke")
async def revoke_consent_endpoint(
    request_data: ConsentRevokeRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Отозвать согласие на обработку ПДн"""
    # Проверяем пароль
    user = await get_user_by_id(db, current_user["id"])
    if not verify_password(request_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный пароль"
        )
    
    success = await revoke_consent(db, request_data.consent_id, current_user["id"])
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Не удалось отозвать согласие. Возможно, оно уже отозвано."
        )
    
    return {
        "status": "success",
        "message": "Согласие отозвано"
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


# ==================== ADMIN ENDPOINTS ====================

@router.get("/admin/users/pending", response_model=UsersPendingResponse)
async def get_pending_users_list(
    current_admin: dict = Depends(get_current_admin_user),
    db: AsyncSession = Depends(get_db)
):
    """Получить список пользователей, ожидающих подтверждения (только админ)"""
    users = await get_pending_users(db)
    
    pending_users = []
    for user in users:
        has_consent = await has_active_consent(db, user.id)
        pending_users.append({
            "id": user.id,
            "user_id": user.user_id,
            "last_name": user.last_name,
            "first_name": user.first_name,
            "middle_name": user.middle_name,
            "status": user.status.value,
            "created_at": user.created_at,
            "has_active_consent": has_consent
        })
    
    return {"users": pending_users}


@router.post("/admin/users/{user_id}/confirm", response_model=UserStatusUpdateResponse)
async def confirm_user(
    user_id: int,
    current_admin: dict = Depends(get_current_admin_user),
    db: AsyncSession = Depends(get_db)
):
    """Подтвердить пользователя (только админ)"""
    user = await get_user_by_id(db, user_id)
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Пользователь не найден"
        )
    
    await update_user_status(db, user, UserStatus.ACTIVE)
    
    return {
        "status": "success",
        "message": f"Пользователь {user.user_id} подтверждён",
        "user_id": user.user_id,
        "new_status": UserStatus.ACTIVE.value
    }


@router.post("/admin/users/{user_id}/block", response_model=UserStatusUpdateResponse)
async def block_user(
    user_id: int,
    current_admin: dict = Depends(get_current_admin_user),
    db: AsyncSession = Depends(get_db)
):
    """Заблокировать пользователя (только админ)"""
    user = await get_user_by_id(db, user_id)
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Пользователь не найден"
        )
    
    await update_user_status(db, user, UserStatus.BLOCKED)
    
    return {
        "status": "success",
        "message": f"Пользователь {user.user_id} заблокирован",
        "user_id": user.user_id,
        "new_status": UserStatus.BLOCKED.value
    }
