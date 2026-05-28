from fastapi import APIRouter, Depends, HTTPException, status, File, UploadFile, Form, Header
from sqlalchemy.orm import Session
from datetime import datetime
import os
import uuid
import hashlib
from typing import List

from ..database import get_db
from ..models import User, Document, UserStatus, Session as SessionModel
from ..schemas import DocumentInfo
from ..config import STORAGE_PATH


def get_current_user(
    x_token: str = Header(None, alias="X-Token"),
    db: Session = Depends(get_db)
):
    """Get current authenticated user"""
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
    
    return user


router = APIRouter(prefix="/api/docs", tags=["documents"])


@router.post("/upload", response_model=dict)
async def upload_document(
    file: UploadFile = File(...),
    comment: str = Form(""),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Загрузка PDF документа на сервер"""
    # Check user status
    if current_user.status != UserStatus.active.value:
        raise HTTPException(status_code=403, detail="Аккаунт не активен")
    
    # Validate file type
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Только PDF файлы разрешены")
    
    # Read file
    file_content = await file.read()
    
    # Validate PDF signature
    if not file_content.startswith(b'%PDF'):
        raise HTTPException(status_code=400, detail="Невалидный PDF файл")
    
    # Generate unique filename
    stored_filename = f"{uuid.uuid4()}.pdf"
    
    # Compute hash
    sha256_hash = hashlib.sha256(file_content).hexdigest()
    
    # Save file
    os.makedirs(STORAGE_PATH, exist_ok=True)
    file_path = os.path.join(STORAGE_PATH, stored_filename)
    with open(file_path, 'wb') as f:
        f.write(file_content)
    
    # Create document record
    db_doc = Document(
        user_id=current_user.id,
        original_filename=file.filename,
        stored_filename=stored_filename,
        file_size=len(file_content),
        mime_type="application/pdf",
        sha256_hash=sha256_hash,
        comment=comment
    )
    
    db.add(db_doc)
    db.commit()
    db.refresh(db_doc)
    
    return {
        "status": "success",
        "message": "Документ загружен",
        "document_id": db_doc.id,
        "filename": file.filename,
        "hash": sha256_hash[:16] + "..."
    }


@router.post("/upload-multiple", response_model=dict)
async def upload_multiple_documents(
    files: list[UploadFile] = File(...),
    comment: str = Form(""),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Загрузка нескольких PDF документов на сервер"""
    # Check user status
    if current_user.status != UserStatus.active.value:
        raise HTTPException(status_code=403, detail="Аккаунт не активен")
    
    uploaded_count = 0
    failed_count = 0
    uploaded_docs = []
    
    os.makedirs(STORAGE_PATH, exist_ok=True)
    
    for file in files:
        try:
            # Validate file type
            if not file.filename.lower().endswith('.pdf'):
                failed_count += 1
                continue
            
            # Read file
            file_content = await file.read()
            
            # Validate PDF signature
            if not file_content.startswith(b'%PDF'):
                failed_count += 1
                continue
            
            # Generate unique filename
            stored_filename = f"{uuid.uuid4()}.pdf"
            
            # Compute hash
            sha256_hash = hashlib.sha256(file_content).hexdigest()
            
            # Save file
            file_path = os.path.join(STORAGE_PATH, stored_filename)
            with open(file_path, 'wb') as f:
                f.write(file_content)
            
            # Create document record
            db_doc = Document(
                user_id=current_user.id,
                original_filename=file.filename,
                stored_filename=stored_filename,
                file_size=len(file_content),
                mime_type="application/pdf",
                sha256_hash=sha256_hash,
                comment=comment
            )
            
            db.add(db_doc)
            uploaded_count += 1
            uploaded_docs.append({
                "id": db_doc.id,
                "filename": file.filename
            })
            
        except Exception as e:
            failed_count += 1
    
    db.commit()
    
    return {
        "status": "success",
        "message": f"Загружено файлов: {uploaded_count}",
        "uploaded_count": uploaded_count,
        "failed_count": failed_count,
        "documents": uploaded_docs
    }


@router.get("/", response_model=List[DocumentInfo])
async def get_my_documents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Получить список моих документов"""
    documents = db.query(Document).filter(Document.user_id == current_user.id).all()
    return documents


@router.get("/{doc_id}")
async def download_document(
    doc_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Скачать документ"""
    from fastapi.responses import FileResponse
    
    document = db.query(Document).filter(
        Document.id == doc_id,
        Document.user_id == current_user.id
    ).first()
    
    if not document:
        raise HTTPException(status_code=404, detail="Документ не найден")
    
    file_path = os.path.join(STORAGE_PATH, document.stored_filename)
    
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Файл не найден на сервере")
    
    return FileResponse(
        file_path,
        media_type="application/pdf",
        filename=document.original_filename
    )


@router.delete("/{doc_id}", response_model=dict)
async def delete_document(
    doc_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Удалить документ"""
    document = db.query(Document).filter(
        Document.id == doc_id,
        Document.user_id == current_user.id
    ).first()
    
    if not document:
        raise HTTPException(status_code=404, detail="Документ не найден")
    
    # Delete file from storage
    file_path = os.path.join(STORAGE_PATH, document.stored_filename)
    if os.path.exists(file_path):
        os.remove(file_path)
    
    # Delete from DB
    db.delete(document)
    db.commit()
    
    return {"status": "success", "message": "Документ удалён"}
