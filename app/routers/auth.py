from fastapi import APIRouter, Depends, HTTPException, status, Form
from sqlalchemy.orm import Session
from datetime import datetime, timedelta

from ..database import get_db
from ..models import User, Session as SessionModel
from ..schemas import UserRegister, UserLogin, TokenResponse
from ..auth import hash_password, verify_password, generate_ecc_keypair, create_access_token

router = APIRouter(prefix="/api", tags=["auth"])


@router.post("/register", response_model=dict)
async def register(
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db)
):
    """Register a new user"""
    # Check if user exists
    existing_user = db.query(User).filter(User.username == username).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Пользователь уже зарегистрирован")
    
    # Generate ECC key pair
    private_pem, public_pem, priv_key, pub_key = generate_ecc_keypair()
    
    # Hash password
    password_hash = hash_password(password)
    
    # Create user
    db_user = User(
        username=username,
        password_hash=password_hash.encode('utf-8') if isinstance(password_hash, str) else password_hash,
        public_key_pem=public_pem,
        private_key_pem=private_pem
    )
    
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    
    return {"status": "success", "message": f"Пользователь {username} зарегистрирован"}


@router.post("/login", response_model=TokenResponse)
async def login(
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db)
):
    """Login and get access token"""
    user = db.query(User).filter(User.username == username).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    
    # Verify password
    if not verify_password(password, user.password_hash.decode('utf-8') if isinstance(user.password_hash, bytes) else user.password_hash):
        raise HTTPException(status_code=401, detail="Неверный пароль")
    
    # Create session token
    token = create_access_token(data={"sub": username})
    expires_at = datetime.utcnow() + timedelta(minutes=30)
    
    # Store session in DB
    session = SessionModel(
        user_id=user.id,
        token=token,
        expires_at=expires_at
    )
    db.add(session)
    db.commit()
    
    return {
        "status": "success",
        "token": token,
        "user_id": user.id,
        "username": user.username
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
