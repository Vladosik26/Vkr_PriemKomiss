from fastapi import APIRouter, Depends, HTTPException, status, Form, Request, Header, Query
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import List

from ..database import get_db
from ..models import User, ConsentRecord, Document, UserStatus, Session as SessionModel
from ..schemas import UserRegister, UserLogin, TokenResponse, UserInfo, ConsentRecordSchema, RevokeConsentRequest
from ..auth import hash_password, verify_password, create_access_token
from ..crypto_service import encrypt_passport_data, decrypt_passport_data

router = APIRouter(prefix="/api", tags=["auth"])


def get_current_user(
    x_token: str = Header(None, alias="X-Token"),
    token_query: str = Query(None, alias="token"),
    db: Session = Depends(get_db)
):
    """Get current authenticated user"""
    token = x_token or token_query
    if not token:
        raise HTTPException(status_code=401, detail="Требуется авторизация")
    
    session = db.query(SessionModel).filter(
        SessionModel.token == token,
        SessionModel.expires_at > datetime.utcnow()
    ).first()
    
    if not session:
        raise HTTPException(status_code=401, detail="Недействительная сессия")
    
    user = db.query(User).filter(User.id == session.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    
    return user


@router.post("/register", response_model=dict)
async def register(
    request: Request,
    surname: str = Form(...),
    first_name: str = Form(...),
    patronymic: str = Form(None),
    passport_series: str = Form(...),
    passport_number: str = Form(...),
    password: str = Form(...),
    consent_accepted: bool = Form(...),
    db: Session = Depends(get_db)
):
    """Регистрация пользователя с согласием на обработку ПДн"""
    # Validate passport format
    if not passport_series.isdigit() or len(passport_series) != 4:
        raise HTTPException(status_code=400, detail="Серия паспорта должна содержать 4 цифры")
    if not passport_number.isdigit() or len(passport_number) != 6:
        raise HTTPException(status_code=400, detail="Номер паспорта должен содержать 6 цифр")
    
    # Check consent
    if not consent_accepted:
        raise HTTPException(status_code=400, detail="Необходимо согласие на обработку персональных данных")
    
    # Check if user already exists (by passport data)
    existing_user = db.query(User).filter(
        User.surname == surname,
        User.first_name == first_name
    ).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Пользователь с такими данными уже зарегистрирован")
    
    # Hash password
    password_hash = hash_password(password)
    
    # Encrypt passport data
    passport_series_encrypted = encrypt_passport_data(passport_series)
    passport_number_encrypted = encrypt_passport_data(passport_number)
    
    # Create user with pending status
    db_user = User(
        surname=surname,
        first_name=first_name,
        patronymic=patronymic,
        passport_series_encrypted=passport_series_encrypted,
        passport_number_encrypted=passport_number_encrypted,
        password_hash=password_hash.encode('utf-8') if isinstance(password_hash, str) else password_hash,
        status=UserStatus.pending.value
    )
    
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    
    # Create consent record
    consent = ConsentRecord(
        user_id=db_user.id,
        consent_version="v1",
        is_active=True,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent", "")[:500]
    )
    db.add(consent)
    db.commit()
    
    return {"status": "success", "message": f"Пользователь {surname} {first_name} зарегистрирован. Ожидайте подтверждения администратора."}


@router.post("/login", response_model=TokenResponse)
async def login(
    surname: str = Form(...),
    passport_series: str = Form(...),
    passport_number: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db)
):
    """Вход в систему по фамилии и паспортным данным"""
    # Find user by surname (we'll check passport after decryption)
    users = db.query(User).filter(User.surname == surname).all()
    
    user = None
    for u in users:
        try:
            decrypted_series = decrypt_passport_data(u.passport_series_encrypted)
            decrypted_number = decrypt_passport_data(u.passport_number_encrypted)
            if decrypted_series == passport_series and decrypted_number == passport_number:
                user = u
                break
        except Exception:
            continue
    
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    
    # Check account status
    if user.status == UserStatus.pending.value:
        raise HTTPException(status_code=403, detail="Аккаунт ещё не подтверждён администратором")
    if user.status == UserStatus.blocked.value:
        raise HTTPException(status_code=403, detail="Аккаунт заблокирован")
    
    # Verify password
    if not verify_password(password, user.password_hash.decode('utf-8') if isinstance(user.password_hash, bytes) else user.password_hash):
        raise HTTPException(status_code=401, detail="Неверный пароль")
    
    # Check consent status
    active_consent = db.query(ConsentRecord).filter(
        ConsentRecord.user_id == user.id,
        ConsentRecord.is_active == True
    ).first()
    
    if not active_consent:
        raise HTTPException(status_code=403, detail="Требуется новое согласие на обработку персональных данных")
    
    # Create session token
    token = create_access_token(data={"sub": str(user.id)})
    expires_at = datetime.utcnow() + timedelta(minutes=30)
    
    # Store session in DB
    session = SessionModel(
        user_id=user.id,
        token=token,
        expires_at=expires_at
    )
    db.add(session)
    db.commit()
    
    full_name = f"{user.surname} {user.first_name}"
    if user.patronymic:
        full_name += f" {user.patronymic}"
    
    return {
        "status": "success",
        "token": token,
        "user_id": user.id,
        "full_name": full_name
    }


@router.post("/logout")
async def logout(
    token: str = Form(...),
    db: Session = Depends(get_db)
):
    """Logout and invalidate token"""
    session = db.query(SessionModel).filter(SessionModel.token == token).first()
    if session:
        db.delete(session)
        db.commit()
    
    return {"status": "success", "message": "Выход выполнен"}


@router.get("/me", response_model=UserInfo)
async def get_current_user_info(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get current user information"""
    return UserInfo(
        id=current_user.id,
        surname=current_user.surname,
        first_name=current_user.first_name,
        patronymic=current_user.patronymic,
        status=current_user.status,
        created_at=current_user.created_at,
        confirmed_at=current_user.confirmed_at
    )


@router.get("/consents", response_model=List[ConsentRecordSchema])
async def get_user_consents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get user's consent records"""
    consents = db.query(ConsentRecord).filter(ConsentRecord.user_id == current_user.id).all()
    return consents


@router.post("/consent/revoke", response_model=dict)
async def revoke_consent(
    request: RevokeConsentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Отзыв согласия на обработку ПДн (152-ФЗ)"""
    # Verify password
    if not verify_password(request.password, current_user.password_hash.decode('utf-8') if isinstance(current_user.password_hash, bytes) else current_user.password_hash):
        raise HTTPException(status_code=401, detail="Неверный пароль")
    
    # Deactivate all active consents
    active_consents = db.query(ConsentRecord).filter(
        ConsentRecord.user_id == current_user.id,
        ConsentRecord.is_active == True
    ).all()
    
    for consent in active_consents:
        consent.is_active = False
        consent.revoked_at = datetime.utcnow()
    
    db.commit()
    
    return {"status": "success", "message": "Согласие на обработку персональных данных отозвано"}
