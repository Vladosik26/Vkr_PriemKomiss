import os
import io
import json
import time
import zipfile
import urllib.parse
from datetime import datetime
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, File, UploadFile, Form, Header, Query
from fastapi.responses import HTMLResponse, Response, StreamingResponse
from sqlalchemy.orm import Session
from PIL import Image
from cryptography.hazmat.primitives.asymmetric import ec

from ..database import get_db
from ..models import User, Message, Session as SessionModel
from ..schemas import MessageInfo, VerifyResponse
from ..auth import load_private_key_from_pem, load_public_key_from_pem, compute_pdf_hash, sign_data, verify_signature
from ..crypto_service import (
    derive_symmetric_key, encrypt_pdf_for_recipient, decrypt_pdf_for_recipient,
    pdf_page_to_image, validate_pdf_structure, get_image_capacity,
    embed_data, extract_data
)
from ..config import NONCE_SIZE, PDF_DPI, MAX_PAYLOAD_SIZE

# Server ECC key (in production, store securely)
SERVER_ECC_PRIVATE = ec.generate_private_key(ec.SECP256R1())
SERVER_ECC_PUBLIC = SERVER_ECC_PRIVATE.public_key()

router = APIRouter(prefix="/api", tags=["documents"])


def get_current_user(
    x_token: Optional[str] = Header(None, alias="X-Token"),
    token_query: Optional[str] = Query(None, alias="token"),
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


@router.post("/send")
async def send_pdf(
    recipient_username: str = Form(...),
    comment: str = Form(""),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Send encrypted PDF with stego certificate"""
    # Find recipient
    recipient = db.query(User).filter(User.username == recipient_username).first()
    if not recipient:
        raise HTTPException(status_code=404, detail=f"Получатель {recipient_username} не найден")
    
    if recipient.id == current_user.id:
        raise HTTPException(status_code=400, detail="Нельзя отправить файл самому себе")
    
    # Read PDF
    pdf_bytes = await file.read()
    
    # Validate PDF
    pdf_info = validate_pdf_structure(pdf_bytes)
    if not pdf_info["valid"]:
        raise HTTPException(status_code=400, detail=f"Невалидный PDF: {pdf_info.get('error')}")
    
    # Compute hash and sign
    pdf_hash = compute_pdf_hash(pdf_bytes)
    timestamp = int(time.time())
    
    sender_priv_key = load_private_key_from_pem(current_user.private_key_pem)
    signature = sign_data(bytes.fromhex(pdf_hash), sender_priv_key)
    
    # Create metadata
    metadata = {
        "sender": current_user.username,
        "recipient": recipient_username,
        "timestamp": timestamp,
        "comment": comment,
        "pdf_hash": pdf_hash,
        "pdf_info": {
            "pages": pdf_info["pages"],
            "file_size": pdf_info["file_size"],
            "filename": file.filename
        },
        "signature": signature.hex()
    }
    
    # Encrypt metadata for steganography
    recipient_pub_key = load_public_key_from_pem(recipient.public_key_pem)
    shared_secret = SERVER_ECC_PRIVATE.exchange(ec.ECDH(), recipient_pub_key)
    sym_key = derive_symmetric_key(shared_secret)
    
    nonce = os.urandom(NONCE_SIZE)
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms
    cipher = Cipher(algorithms.ChaCha20(sym_key, nonce), mode=None)
    encryptor = cipher.encryptor()
    
    metadata_json = json.dumps(metadata).encode('utf-8')
    encrypted_metadata = encryptor.update(metadata_json) + encryptor.finalize()
    
    stego_payload = nonce + encrypted_metadata
    
    # Convert PDF to image and embed data
    try:
        cover_image = pdf_page_to_image(pdf_bytes, page_num=0, dpi=PDF_DPI)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Ошибка конвертации PDF: {str(e)}")
    
    if len(stego_payload) > get_image_capacity(cover_image):
        raise HTTPException(status_code=400, detail="Изображение первой страницы слишком маленькое для внедрения данных.")
    
    protected_image = embed_data(cover_image, stego_payload)
    
    img_buf = io.BytesIO()
    protected_image.save(img_buf, format="PNG", compress_level=0)
    certificate_bytes = img_buf.getvalue()
    
    # Encrypt original PDF for recipient
    encrypted_package = encrypt_pdf_for_recipient(pdf_bytes, recipient_pub_key, SERVER_ECC_PRIVATE)
    
    # Store message in DB
    db_message = Message(
        sender_id=current_user.id,
        recipient_id=recipient.id,
        original_pdf_hash=pdf_hash,
        encrypted_pdf_data=json.dumps(encrypted_package).encode('utf-8'),
        certificate_image=certificate_bytes,
        metadata_json=json.dumps(metadata),
        comment=comment
    )
    
    db.add(db_message)
    db.commit()
    db.refresh(db_message)
    
    return {
        "status": "success",
        "message_id": db_message.id,
        "pdf_info": {
            "filename": file.filename,
            "pages": pdf_info["pages"],
            "hash": pdf_hash[:16] + "..."
        }
    }


@router.get("/inbox", response_model=dict)
async def get_inbox(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get user's inbox messages"""
    messages = db.query(Message).filter(Message.recipient_id == current_user.id).all()
    
    return {
        "messages": [
            {
                "id": m.id,
                "from": m.sender.username,
                "timestamp": m.timestamp.timestamp() if m.timestamp else None,
                "comment": m.comment or "",
                "filename": json.loads(m.metadata_json).get("pdf_info", {}).get("filename", "document.pdf")
            }
            for m in messages
        ]
    }


@router.post("/verify/{msg_id}", response_model=VerifyResponse)
async def verify_message(
    msg_id: int,
    original_pdf: Optional[UploadFile] = File(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Verify message authenticity and integrity"""
    message = db.query(Message).filter(
        Message.id == msg_id,
        Message.recipient_id == current_user.id
    ).first()
    
    if not message:
        raise HTTPException(status_code=404, detail="Сообщение не найдено")
    
    try:
        # Extract metadata from stego image
        image = Image.open(io.BytesIO(message.certificate_image)).convert("RGB")
        payload = extract_data(image)
        nonce, encrypted_metadata = payload[:NONCE_SIZE], payload[NONCE_SIZE:]
        
        # Decrypt metadata
        shared_secret = SERVER_ECC_PRIVATE.exchange(ec.ECDH(), load_public_key_from_pem(current_user.public_key_pem))
        sym_key = derive_symmetric_key(shared_secret)
        
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms
        cipher = Cipher(algorithms.ChaCha20(sym_key, nonce), mode=None)
        decryptor = cipher.decryptor()
        metadata_json = decryptor.update(encrypted_metadata) + decryptor.finalize()
        metadata = json.loads(metadata_json.decode('utf-8'))
        
        # Verify signature
        sender = db.query(User).filter(User.username == metadata["sender"]).first()
        if not sender:
            return VerifyResponse(
                verified=False,
                reason="Отправитель не найден"
            )
        
        sender_pub_key = load_public_key_from_pem(sender.public_key_pem)
        signature = bytes.fromhex(metadata["signature"])
        stored_pdf_hash = bytes.fromhex(metadata["pdf_hash"])
        
        is_signature_valid = verify_signature(stored_pdf_hash, signature, sender_pub_key)
        
        if not is_signature_valid:
            return VerifyResponse(
                verified=False,
                signature_valid=False,
                reason="Цифровая подпись недействительна",
                sender=metadata["sender"],
                timestamp=datetime.fromtimestamp(metadata["timestamp"])
            )
        
        result = {
            "verified": True,
            "signature_valid": True,
            "sender": metadata["sender"],
            "timestamp": datetime.fromtimestamp(metadata["timestamp"]),
            "comment": metadata.get("comment", ""),
            "expected_filename": metadata.get("pdf_info", {}).get("filename", "document.pdf")
        }
        
        # Check file integrity if provided
        if original_pdf:
            uploaded_pdf_bytes = await original_pdf.read()
            uploaded_hash = compute_pdf_hash(uploaded_pdf_bytes)
            
            if uploaded_hash == metadata["pdf_hash"]:
                result["file_integrity"] = "OK - файл не изменялся"
            else:
                result["verified"] = False
                result["file_integrity"] = "FAIL - хеш файла не совпадает"
                result["reason"] = "Предоставленный файл отличается от оригинала"
        else:
            result["file_integrity"] = "NOT_CHECKED - загрузите файл для полной проверки"
            result["warning"] = "Подпись верна, но целостность файла не проверена"
        
        return VerifyResponse(**result)
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return VerifyResponse(
            verified=False,
            reason=f"Ошибка проверки: {str(e)}"
        )


@router.get("/download/{msg_id}")
async def download_package(
    msg_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Download ZIP archive with PDF and certificate"""
    message = db.query(Message).filter(
        Message.id == msg_id,
        Message.recipient_id == current_user.id
    ).first()
    
    if not message:
        raise HTTPException(status_code=404, detail="Сообщение не найдено")
    
    try:
        # Decrypt PDF
        encrypted_package = json.loads(message.encrypted_pdf_data.decode('utf-8'))
        recipient_priv_key = load_private_key_from_pem(current_user.private_key_pem)
        original_pdf_bytes = decrypt_pdf_for_recipient(encrypted_package, recipient_priv_key, SERVER_ECC_PUBLIC)
        
        # Create ZIP archive
        zip_buffer = io.BytesIO()
        metadata = json.loads(message.metadata_json)
        filename = metadata.get("pdf_info", {}).get("filename", "document.pdf")
        
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            zip_file.writestr(filename, original_pdf_bytes)
            zip_file.writestr("certificate.png", message.certificate_image)
            
            info_text = f"""PDF Crypto-Stego Service
========================
Отправитель: {message.sender.username}
Дата: {message.timestamp.strftime('%Y-%m-%d %H:%M:%S') if message.timestamp else '-'}
Комментарий: {message.comment or '—'}
Хеш документа: {message.original_pdf_hash}

Для проверки целостности:
1. Откройте этот архив
2. Загрузите certificate.png на сайт сервиса
3. Нажмите "Проверить" и укажите файл {filename}
4. Сервис подтвердит подлинность документа
"""
            zip_file.writestr("README.txt", info_text.encode('utf-8'))
        
        zip_buffer.seek(0)
        
        # Handle filename encoding
        ascii_fallback = "".join(c for c in filename if c.isascii() and (c.isalnum() or c in '._-')).strip()
        if not ascii_fallback:
            ascii_fallback = "document"
            
        utf8_encoded = urllib.parse.quote(filename, safe='')
        disposition = f'attachment; filename="secure_{ascii_fallback}.zip"; filename*=UTF-8\'\'secure_{utf8_encoded}.zip'
        
        return StreamingResponse(
            zip_buffer,
            media_type="application/zip",
            headers={"Content-Disposition": disposition}
        )
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Ошибка при подготовке архива: {str(e)}")


@router.get("/download/certificate/{msg_id}")
async def download_certificate_only(
    msg_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Download only the stego certificate"""
    message = db.query(Message).filter(
        Message.id == msg_id,
        Message.recipient_id == current_user.id
    ).first()
    
    if not message:
        raise HTTPException(status_code=404, detail="Сообщение не найдено")
    
    return Response(
        content=message.certificate_image,
        media_type="image/png",
        headers={"Content-Disposition": f'attachment; filename="certificate_{msg_id}.png"'}
    )
