from fastapi import APIRouter, Depends, HTTPException, status, Form, Request, Header
from sqlalchemy.orm import Session
from datetime import datetime
from typing import List

from ..database import get_db
from ..models import User, ConsentRecord, Document, UserStatus, Session as SessionModel
from ..schemas import UserInfo
from ..auth import verify_password

router = APIRouter(prefix="/api/admin", tags=["admin"])


def get_admin_user(
    x_token: str = Header(None, alias="X-Token"),
    db: Session = Depends(get_db)
):
    """Get admin user (first user in system is admin)"""
    if not x_token:
        raise HTTPException(status_code=401, detail="Требуется авторизация")
    
    session = db.query(SessionModel).filter(
        SessionModel.token == x_token,
        SessionModel.expires_at > datetime.utcnow()
    ).first()
    
    if not session:
        raise HTTPException(status_code=401, detail="Недействительная сессия")
    
    user = db.query(User).filter(User.id == session.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    
    # First user (id=1) is admin by default
    if user.id != 1:
        raise HTTPException(status_code=403, detail="Требуется права администратора")
    
    return user


@router.get("/users/pending", response_model=List[UserInfo])
async def get_pending_users(
    current_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    """Get all users pending confirmation"""
    users = db.query(User).filter(User.status == UserStatus.pending.value).all()
    return [
        UserInfo(
            id=u.id,
            surname=u.surname,
            first_name=u.first_name,
            patronymic=u.patronymic,
            status=u.status,
            created_at=u.created_at,
            confirmed_at=u.confirmed_at
        )
        for u in users
    ]


@router.post("/users/{user_id}/confirm", response_model=dict)
async def confirm_user(
    user_id: int,
    admin_comment: str = Form(""),
    current_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    """Confirm user account"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    
    if user.status != UserStatus.pending.value:
        raise HTTPException(status_code=400, detail=f"Пользователь уже {user.status}")
    
    user.status = UserStatus.active.value
    user.confirmed_at = datetime.utcnow()
    user.confirmed_by_admin_id = current_user.id
    user.admin_comment = admin_comment
    
    db.commit()
    
    return {"status": "success", "message": f"Пользователь {user.surname} {user.first_name} подтверждён"}


@router.post("/users/{user_id}/block", response_model=dict)
async def block_user(
    user_id: int,
    admin_comment: str = Form(""),
    current_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    """Block user account"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    
    user.status = UserStatus.blocked.value
    user.admin_comment = admin_comment
    
    db.commit()
    
    return {"status": "success", "message": f"Пользователь {user.surname} {user.first_name} заблокирован"}


@router.get("/users", response_model=List[UserInfo])
async def get_all_users(
    current_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    """Get all users"""
    users = db.query(User).all()
    return [
        UserInfo(
            id=u.id,
            surname=u.surname,
            first_name=u.first_name,
            patronymic=u.patronymic,
            status=u.status,
            created_at=u.created_at,
            confirmed_at=u.confirmed_at
        )
        for u in users
    ]
