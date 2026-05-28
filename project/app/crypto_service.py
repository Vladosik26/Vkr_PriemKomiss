# -*- coding: utf-8 -*-
"""
Криптографический сервис
КЛЮЧЕВАЯ ОСОБЕННОСТЬ: Гибридное шифрование ECC + ChaCha20 (без AES!)

Схема работы:
1. ECDH (Elliptic Curve Diffie-Hellman) для выработки общего секрета
2. HKDF для деривации симметричного ключа из общего секрета
3. ChaCha20 для шифрования данных симметричным ключом
4. ECDSA для цифровой подписи
"""
import os
import json
import hashlib
from typing import Dict, Any
from io import BytesIO

import numpy as np
from PIL import Image
import fitz  # PyMuPDF

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms
from cryptography.exceptions import InvalidSignature

from app.config import get_settings

settings = get_settings()


# ==========================================
# КРИПТОГРАФИЧЕСКИЕ ФУНКЦИИ
# ==========================================

def derive_symmetric_key(shared_secret: bytes, info: bytes = b'pdf-stego-v2') -> bytes:
    """
    Derive 32-byte key from ECDH shared secret using HKDF-SHA256
    
    Args:
        shared_secret: Общий секрет от ECDH
        info: Контекстная информация для деривации
    
    Returns:
        32-байтовый ключ для ChaCha20
    """
    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=info
    ).derive(shared_secret)


def compute_pdf_hash(pdf_bytes: bytes) -> bytes:
    """Вычисляет SHA-256 хеш PDF-файла"""
    return hashlib.sha256(pdf_bytes).digest()


def sign_data(data_bytes: bytes, private_key) -> bytes:
    """
    Подписывает данные с использованием ECDSA
    
    Args:
        data_bytes: Данные для подписи
        private_key: Приватный ECC ключ отправителя
    
    Returns:
        DER-кодированная подпись
    """
    return private_key.sign(data_bytes, ec.ECDSA(hashes.SHA256()))


def verify_signature(data_bytes: bytes, signature: bytes, public_key) -> bool:
    """
    Проверяет цифровую подпись ECDSA
    
    Args:
        data_bytes: Оригинальные данные
        signature: Подпись
        public_key: Публичный ключ подписанта
    
    Returns:
        True если подпись валидна
    """
    try:
        public_key.verify(signature, data_bytes, ec.ECDSA(hashes.SHA256()))
        return True
    except InvalidSignature:
        return False


def encrypt_with_ecc_chacha20(
    plaintext: bytes, 
    recipient_public_key,
    sender_private_key
) -> Dict[str, bytes]:
    """
    🔐 ГИБРИДНОЕ ШИФРОВАНИЕ: ECC + ChaCha20 (без AES!)
    
    Схема:
    1. Отправитель вычисляет общий секрет через ECDH (свой приватный + публичный получателя)
    2. Из общего секрета через HKDF выводится 32-байтовый ключ
    3. Данные шифруются через ChaCha20 с этим ключом
    
    Args:
        plaintext: Исходные данные для шифрования
        recipient_public_key: Публичный ECC ключ получателя
        sender_private_key: Приватный ECC ключ отправителя
    
    Returns:
        Словарь с зашифрованными данными:
        - encrypted_data: Зашифрованный текст
        - ephemeral_public_key: Эфемерный публичный ключ (для расшифровки)
        - nonce: Nonce для ChaCha20
    """
    # ECDH: вычисляем общий секрет
    shared_secret = sender_private_key.exchange(ec.ECDH(), recipient_public_key)
    
    # HKDF: выводим симметричный ключ из общего секрета
    symmetric_key = derive_symmetric_key(shared_secret)
    
    # Генерируем случайный nonce для ChaCha20
    nonce = os.urandom(settings.NONCE_SIZE)
    
    # Шифруем данные через ChaCha20
    cipher = Cipher(algorithms.ChaCha20(symmetric_key, nonce), mode=None)
    encryptor = cipher.encryptor()
    encrypted_data = encryptor.update(plaintext) + encryptor.finalize()
    
    return {
        "encrypted_data": encrypted_data,
        "nonce": nonce
        # Примечание: публичный ключ не нужен, получатель использует свой приватный + публичный отправителя
    }


def decrypt_with_ecc_chacha20(
    encrypted_package: Dict[str, bytes],
    recipient_private_key,
    sender_public_key
) -> bytes:
    """
    🔓 РАСШИФРОВКА: ECC + ChaCha20 (без AES!)
    
    Схема:
    1. Получатель вычисляет тот же общий секрет через ECDH (свой приватный + публичный отправителя)
    2. Из общего секрета через HKDF выводится тот же 32-байтовый ключ
    3. Данные расшифровываются через ChaCha20
    
    Args:
        encrypted_package: Словарь с зашифрованными данными
        recipient_private_key: Приватный ECC ключ получателя
        sender_public_key: Публичный ECC ключ отправителя
    
    Returns:
        Расшифрованные данные
    """
    # ECDH: вычисляем общий секрет (тот же самый что и при шифровании)
    shared_secret = recipient_private_key.exchange(ec.ECDH(), sender_public_key)
    
    # HKDF: выводим симметричный ключ
    symmetric_key = derive_symmetric_key(shared_secret)
    
    # Извлекаем nonce
    nonce = encrypted_package["nonce"]
    encrypted_data = encrypted_package["encrypted_data"]
    
    # Расшифровываем через ChaCha20
    cipher = Cipher(algorithms.ChaCha20(symmetric_key, nonce), mode=None)
    decryptor = cipher.decryptor()
    plaintext = decryptor.update(encrypted_data) + decryptor.finalize()
    
    return plaintext


def encrypt_metadata_for_stego(
    metadata: Dict[str, Any],
    recipient_public_key,
    server_private_key
) -> bytes:
    """
    Шифрует метаданные для внедрения в стего-изображение
    
    Args:
        metadata: Метаданные для шифрования
        recipient_public_key: Публичный ключ получателя
        server_private_key: Приватный ключ сервера
    
    Returns:
        Зашифрованные данные (nonce + ciphertext)
    """
    metadata_json = json.dumps(metadata).encode('utf-8')
    
    # Используем гибридное шифрование ECC + ChaCha20
    encrypted_package = encrypt_with_ecc_chacha20(
        metadata_json,
        recipient_public_key,
        server_private_key
    )
    
    # Возвращаем nonce + зашифрованные данные
    return encrypted_package["nonce"] + encrypted_package["encrypted_data"]


def decrypt_metadata_from_stego(
    encrypted_payload: bytes,
    recipient_private_key,
    server_public_key
) -> Dict[str, Any]:
    """
    Расшифровывает метаданные из стего-изображения
    
    Args:
        encrypted_payload: Зашифрованные данные (nonce + ciphertext)
        recipient_private_key: Приватный ключ получателя
        server_public_key: Публичный ключ сервера
    
    Returns:
        Расшифрованные метаданные
    """
    nonce = encrypted_payload[:settings.NONCE_SIZE]
    encrypted_data = encrypted_payload[settings.NONCE_SIZE:]
    
    encrypted_package = {
        "nonce": nonce,
        "encrypted_data": encrypted_data
    }
    
    plaintext = decrypt_with_ecc_chacha20(
        encrypted_package,
        recipient_private_key,
        server_public_key
    )
    
    return json.loads(plaintext.decode('utf-8'))


# ==========================================
# PDF-to-IMAGE КОНВЕРТЕР
# ==========================================

def pdf_page_to_image(
    pdf_bytes: bytes, 
    page_num: int = 0, 
    dpi: int = None
) -> Image.Image:
    """
    Конвертирует указанную страницу PDF в изображение PIL
    
    Args:
        pdf_bytes: Байты PDF файла
        page_num: Номер страницы (0-based)
        dpi: Разрешение в DPI (по умолчанию из настроек)
    
    Returns:
        PIL Image в режиме RGB
    """
    if dpi is None:
        dpi = settings.PDF_DPI
    
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    
    if page_num >= len(doc):
        raise ValueError(f"Страница {page_num} не существует в документе ({len(doc)} страниц)")
    
    page = doc[page_num]
    zoom = dpi / 72
    mat = fitz.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=mat, alpha=False)
    
    doc.close()
    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    return img


def validate_pdf_structure(pdf_bytes: bytes) -> Dict[str, Any]:
    """
    Проверяет базовую валидность PDF и возвращает метаданные
    
    Args:
        pdf_bytes: Байты PDF файла
    
    Returns:
        Словарь с информацией о PDF
    """
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        info = {
            "valid": True,
            "pages": len(doc),
            "title": doc.metadata.get("title", ""),
            "author": doc.metadata.get("author", ""),
            "file_size": len(pdf_bytes)
        }
        doc.close()
        return info
    except Exception as e:
        return {"valid": False, "error": str(e)}


# ==========================================
# СТЕГАНОГРАФИЯ (LSB)
# ==========================================

def get_image_capacity(image: Image.Image) -> int:
    """
    Возвращает максимальную ёмкость изображения в байтах (LSB, RGB)
    
    Ёмкость = (ширина × высота × 3 бита - 32 бита на длину) / 8
    """
    total_bits = image.width * image.height * 3
    return (total_bits - 32) // 8


def embed_data(image: Image.Image, payload: bytes) -> Image.Image:
    """
    Внедряет данные в младшие биты пикселей изображения (LSB)
    
    Формат: [4 байта длины][данные]
    
    Args:
        image: Исходное изображение
        payload: Данные для внедрения
    
    Returns:
        Изображение с внедрёнными данными
    """
    img_array = np.array(image)
    payload_with_len = len(payload).to_bytes(4, byteorder='big') + payload
    
    capacity = get_image_capacity(image)
    if len(payload_with_len) > capacity:
        raise ValueError(
            f"Данные ({len(payload_with_len)} байт) не помещаются в изображение "
            f"(ёмкость: {capacity} байт). Используйте изображение большего размера."
        )
    
    # Очищаем младшие биты
    img_array = img_array & 0xFE
    
    # Преобразуем данные в биты
    bits = np.unpackbits(np.frombuffer(payload_with_len, dtype=np.uint8))
    
    # Внедряем биты в младшие разряды
    flat = img_array.flatten()
    flat[:len(bits)] = flat[:len(bits)] | bits
    
    return Image.fromarray(flat.reshape(img_array.shape))


def extract_data(image: Image.Image) -> bytes:
    """
    Извлекает данные из младших битов изображения (LSB)
    
    Args:
        image: Изображение с внедрёнными данными
    
    Returns:
        Извлечённые данные
    """
    flat = np.array(image).flatten()
    
    # Извлекаем длину (первые 32 бита)
    len_bits = flat[:32] & 1
    payload_len = int("".join(map(str, len_bits.tolist())), 2)
    
    if payload_len == 0 or payload_len > settings.MAX_PAYLOAD_SIZE:
        raise ValueError(f"Недопустимая длина данных: {payload_len}")
    
    # Извлекаем данные
    payload_bits = flat[32:32 + payload_len * 8] & 1
    return np.packbits(payload_bits).tobytes()
