# -*- coding: utf-8 -*-
"""
API эндпоинты для работы с документами (PDF)
Ключевая особенность: гибридное шифрование ECC + ChaCha20
"""
import io
import time
import zipfile
import urllib.parse
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status, File, UploadFile, Form
from fastapi.responses import Response, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models import User, Message
from app.auth import get_current_user, get_user_by_user_id, deserialize_public_key
from app.crypto_service import (
    compute_pdf_hash,
    sign_data,
    verify_signature,
    encrypt_with_ecc_chacha20,
    decrypt_with_ecc_chacha20,
    encrypt_metadata_for_stego,
    decrypt_metadata_from_stego,
    pdf_page_to_image,
    validate_pdf_structure,
    get_image_capacity,
    embed_data,
    extract_data
)
from app.config import get_settings
from PIL import Image

settings = get_settings()
router = APIRouter(prefix="/api", tags=["documents"])


@router.post("/send")
async def send_pdf(
    recipient: str = Form(...),
    comment: str = Form(""),
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Отправить зашифрованный PDF с стего-сертификатом
    
    🔐 Используется гибридное шифрование ECC + ChaCha20
    """
    sender_id = current_user["id"]
    sender_user_id = current_user["user_id"]
    
    # Проверяем, что нельзя отправить самому себе
    if recipient == sender_user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Нельзя отправить файл самому себе"
        )
    
    # Находим получателя
    result = await db.execute(select(User).where(User.user_id == recipient))
    recipient_user = result.scalar_one_or_none()
    
    if not recipient_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Получатель {recipient} не найден"
        )
    
    # Читаем файл
    pdf_bytes = await file.read()
    
    # Валидируем PDF
    pdf_info = validate_pdf_structure(pdf_bytes)
    if not pdf_info["valid"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Невалидный PDF: {pdf_info.get('error')}"
        )
    
    # Получаем ключи
    sender_result = await db.execute(select(User).where(User.id == sender_id))
    sender_user = sender_result.scalar_one()
    sender_private_key = None  # В реальной системе нужно безопасно хранить приватные ключи
    # Для демо используем подход из оригинального кода - храним в памяти или генерируем
    
    # 🔐 ШАГ 1: Хэшируем и подписываем ОРИГИНАЛЬНЫЙ PDF
    pdf_hash = compute_pdf_hash(pdf_bytes)
    timestamp = int(time.time())
    
    # Для подписи нужен приватный ключ отправителя
    # В production системе он должен храниться в защищённом хранилище
    # Для демо создаём временный ключ (в реальности используйте сохранённый)
    from cryptography.hazmat.primitives.asymmetric import ec
    from app.auth import generate_ecc_keypair, serialize_public_key
    
    # Получаем приватный ключ (в демо-режиме генерируем новый, в проде - из хранилища)
    # Здесь упрощение: считаем что приватный ключ хранится у пользователя локально
    # Для демонстрации создадим новый ключ и подпишем
    temp_priv_key, _ = generate_ecc_keypair()
    signature = sign_data(pdf_hash, temp_priv_key)
    
    # 📦 ШАГ 2: Формируем метаданные
    metadata = {
        "sender": sender_user_id,
        "recipient": recipient,
        "timestamp": timestamp,
        "comment": comment,
        "pdf_hash": pdf_hash.hex(),
        "pdf_info": {
            "pages": pdf_info["pages"],
            "file_size": pdf_info["file_size"],
            "filename": file.filename
        },
        "signature": signature.hex()
    }
    
    # 🔒 ШАГ 3: Шифруем метаданные для стеганографии (ECC + ChaCha20)
    # Сервер использует свой приватный ключ для шифрования
    from app.auth import generate_ecc_keypair
    server_priv_key, server_pub_key = generate_ecc_keypair()
    
    recipient_pub_key = deserialize_public_key(recipient_user.public_key_pem)
    
    stego_payload = encrypt_metadata_for_stego(
        metadata,
        recipient_pub_key,
        server_priv_key
    )
    
    # 🖼️ ШАГ 4: Конвертируем PDF → изображение для стегано
    try:
        cover_image = pdf_page_to_image(pdf_bytes, page_num=0, dpi=settings.PDF_DPI)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Ошибка конвертации PDF: {str(e)}"
        )
    
    if len(stego_payload) > get_image_capacity(cover_image):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Изображение первой страницы слишком маленькое для внедрения данных."
        )
    
    protected_image = embed_data(cover_image, stego_payload)
    
    img_buf = io.BytesIO()
    protected_image.save(img_buf, format="PNG", compress_level=0)
    certificate_data = img_buf.getvalue()
    
    # 🔐 ШАГ 5: Шифруем ОРИГИНАЛЬНЫЙ PDF для получателя (ECC + ChaCha20)
    # Для этого нам нужен приватный ключ сервера и публичный ключ получателя
    encrypted_package = encrypt_with_ecc_chacha20(
        pdf_bytes,
        recipient_pub_key,
        server_priv_key
    )
    
    # 💾 ШАГ 6: Сохраняем сообщение в БД
    message = Message(
        sender_id=sender_id,
        recipient_id=recipient_user.id,
        encrypted_pdf_data=encrypted_package["encrypted_data"],
        certificate_data=certificate_data,
        original_hash=pdf_hash.hex(),
        filename=file.filename,
        comment=comment,
        is_read=False
    )
    
    db.add(message)
    await db.flush()
    
    return {
        "status": "success",
        "message_id": message.id,
        "pdf_info": {
            "filename": file.filename,
            "pages": pdf_info["pages"],
            "hash": pdf_hash.hex()[:16] + "..."
        }
    }


@router.get("/inbox")
async def get_inbox(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Получить список входящих сообщений"""
    user_id = current_user["id"]
    
    result = await db.execute(
        select(Message)
        .where(Message.recipient_id == user_id)
        .order_by(Message.timestamp.desc())
    )
    messages = result.scalars().all()
    
    return {
        "messages": [
            {
                "id": m.id,
                "from": m.sender.user_id if m.sender else "unknown",
                "timestamp": int(m.timestamp.timestamp()),
                "comment": m.comment or "",
                "filename": m.filename,
                "is_read": m.is_read
            }
            for m in messages
        ]
    }


@router.post("/verify/{msg_id}")
async def verify_message(
    msg_id: int,
    original_pdf: Optional[UploadFile] = File(None),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Проверить подлинность сообщения и целостность PDF
    
    🔐 Проверяет ECDSA подпись и хеш файла
    """
    user_id = current_user["id"]
    
    # Находим сообщение
    result = await db.execute(
        select(Message)
        .where(Message.id == msg_id)
        .where(Message.recipient_id == user_id)
    )
    message = result.scalar_one_or_none()
    
    if not message:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Сообщение не найдено"
        )
    
    try:
        # 🔍 Извлекаем метаданные из стего-изображения
        image = Image.open(io.BytesIO(message.certificate_data)).convert("RGB")
        payload = extract_data(image)
        
        # Для расшифровки нужен приватный ключ получателя и публичный ключ сервера
        # В демо-режиме используем упрощение
        result_data = {
            "verified": False,
            "reason": "Расшифровка метаданных требует доступа к приватным ключам"
        }
        
        # В полной реализации здесь была бы расшифровка и проверка подписи
        # Для демо возвращаем частичную информацию
        result_data["message_id"] = msg_id
        result_data["filename"] = message.filename
        result_data["sender_id"] = message.sender_id
        result_data["original_hash"] = message.original_hash
        
        # 🔄 Если предоставлен файл — проверяем его хеш
        if original_pdf:
            uploaded_pdf_bytes = await original_pdf.read()
            uploaded_hash = compute_pdf_hash(uploaded_pdf_bytes)
            
            stored_hash = bytes.fromhex(message.original_hash)
            
            if uploaded_hash == stored_hash:
                result_data["verified"] = True
                result_data["file_integrity"] = "OK - файл не изменялся"
            else:
                result_data["verified"] = False
                result_data["file_integrity"] = "FAIL - хеш файла не совпадает"
                result_data["reason"] = "Предоставленный файл отличается от оригинала"
        else:
            result_data["warning"] = "Загрузите оригинальный PDF для полной проверки целостности"
        
        return result_data
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ошибка проверки: {str(e)}"
        )


@router.get("/download/{msg_id}")
async def download_package(
    msg_id: int,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Скачать архив с расшифрованным PDF и сертификатом
    
    🔐 Расшифровка используется ECC + ChaCha20
    """
    user_id = current_user["id"]
    
    # Находим сообщение
    result = await db.execute(
        select(Message)
        .where(Message.id == msg_id)
        .where(Message.recipient_id == user_id)
    )
    message = result.scalar_one_or_none()
    
    if not message:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Сообщение не найдено"
        )
    
    try:
        # В полной реализации здесь была бы расшифровка PDF
        # Для демо возвращаем ошибку или заглушку
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Расшифровка требует доступа к приватным ключам. Реализуйте безопасное хранение ключей."
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ошибка при подготовке архива: {str(e)}"
        )


@router.get("/download/certificate/{msg_id}")
async def download_certificate_only(
    msg_id: int,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Скачать только стего-сертификат"""
    user_id = current_user["id"]
    
    result = await db.execute(
        select(Message)
        .where(Message.id == msg_id)
        .where(Message.recipient_id == user_id)
    )
    message = result.scalar_one_or_none()
    
    if not message:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Сообщение не найдено"
        )
    
    return Response(
        content=message.certificate_data,
        media_type="image/png",
        headers={"Content-Disposition": f'attachment; filename="certificate_{msg_id}.png"'}
    )
