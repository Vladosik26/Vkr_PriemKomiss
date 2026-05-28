import os
import io
import json
import hashlib
import time
from typing import Optional, Tuple, Dict, Any
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes, padding
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.exceptions import InvalidSignature
from PIL import Image
import numpy as np
import fitz  # PyMuPDF

from .config import PDF_DPI, MAX_PAYLOAD_SIZE, NONCE_SIZE, PASSPORT_ENCRYPTION_KEY
from .auth import compute_pdf_hash


# ==========================================
# КРИПТОГРАФИЯ
# ==========================================

def derive_symmetric_key(shared_secret: bytes) -> bytes:
    """Derive 32-byte key from ECDH shared secret using HKDF"""
    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=b'pdf-stego-v2'
    ).derive(shared_secret)


def encrypt_passport_data(data: str) -> bytes:
    """Шифрование паспортных данных используя AES-256-CBC"""
    key = hashlib.sha256(PASSPORT_ENCRYPTION_KEY.encode()).digest()
    iv = os.urandom(16)
    
    padder = padding.PKCS7(128).padder()
    padded_data = padder.update(data.encode('utf-8')) + padder.finalize()
    
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv))
    encryptor = cipher.encryptor()
    encrypted = encryptor.update(padded_data) + encryptor.finalize()
    
    return iv + encrypted


def decrypt_passport_data(encrypted_data: bytes) -> str:
    """Расшифровка паспортных данных"""
    key = hashlib.sha256(PASSPORT_ENCRYPTION_KEY.encode()).digest()
    iv = encrypted_data[:16]
    ciphertext = encrypted_data[16:]
    
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv))
    decryptor = cipher.decryptor()
    padded_data = decryptor.update(ciphertext) + decryptor.finalize()
    
    unpadder = padding.PKCS7(128).unpadder()
    data = unpadder.update(padded_data) + unpadder.finalize()
    
    return data.decode('utf-8')


def encrypt_pdf_for_recipient(pdf_bytes: bytes, recipient_pub_key, server_priv_key) -> dict:
    """
    Шифрует PDF для получателя используя гибридную схему:
    1. Генерируем случайный симметричный ключ
    2. Шифруем данные ключом (AES-256-CBC)
    3. Шифруем симметричный ключ открытым ключом получателя (ECDH + HKDF)
    """
    # Генерация случайного ключа для AES
    aes_key = os.urandom(32)
    aes_iv = os.urandom(16)
    
    # Шифрование данных через AES-256-CBC
    padder = padding.PKCS7(128).padder()
    padded_data = padder.update(pdf_bytes) + padder.finalize()
    
    cipher = Cipher(algorithms.AES(aes_key), modes.CBC(aes_iv))
    encryptor = cipher.encryptor()
    encrypted_data = encryptor.update(padded_data) + encryptor.finalize()
    
    # Шифрование ключа через ECDH
    shared_secret = server_priv_key.exchange(ec.ECDH(), recipient_pub_key)
    key_encryption_key = derive_symmetric_key(shared_secret)
    
    # Шифруем AES-ключ через ChaCha20
    key_nonce = os.urandom(NONCE_SIZE)
    key_cipher = Cipher(algorithms.ChaCha20(key_encryption_key, key_nonce), mode=None)
    key_encryptor = key_cipher.encryptor()
    encrypted_aes_key = key_encryptor.update(aes_key) + key_encryptor.finalize()
    
    return {
        "encrypted_data": encrypted_data.hex(),
        "encrypted_key": (key_nonce + encrypted_aes_key).hex(),
        "iv": aes_iv.hex()
    }


def decrypt_pdf_for_recipient(encrypted_package: dict, recipient_priv_key, server_pub_key) -> bytes:
    """Расшифровывает PDF, полученный от отправителя"""
    # Извлекаем nonce и зашифрованный ключ
    key_payload = bytes.fromhex(encrypted_package["encrypted_key"])
    key_nonce = key_payload[:NONCE_SIZE]
    encrypted_aes_key = key_payload[NONCE_SIZE:]
    
    # Используем приватный ключ получателя + публичный ключ сервера
    shared_secret = recipient_priv_key.exchange(ec.ECDH(), server_pub_key)
    key_encryption_key = derive_symmetric_key(shared_secret)
    
    # Расшифровываем AES-ключ
    key_cipher = Cipher(algorithms.ChaCha20(key_encryption_key, key_nonce), mode=None)
    key_decryptor = key_cipher.decryptor()
    aes_key = key_decryptor.update(encrypted_aes_key) + key_decryptor.finalize()
    
    # Расшифровываем данные через AES-256-CBC
    cipher = Cipher(algorithms.AES(aes_key), modes.CBC(bytes.fromhex(encrypted_package["iv"])))
    decryptor = cipher.decryptor()
    padded_data = decryptor.update(bytes.fromhex(encrypted_package["encrypted_data"])) + decryptor.finalize()
    
    # Убираем паддинг
    unpadder = padding.PKCS7(128).unpadder()
    return unpadder.update(padded_data) + unpadder.finalize()


# ==========================================
# PDF-to-IMAGE КОНВЕРТЕР
# ==========================================
def pdf_page_to_image(pdf_bytes: bytes, page_num: int = 0, dpi: int = PDF_DPI) -> Image.Image:
    """Конвертирует указанную страницу PDF в изображение PIL"""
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


def validate_pdf_structure(pdf_bytes: bytes) -> dict:
    """Проверяет базовую валидность PDF и возвращает метаданные"""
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
    """Возвращает максимальную ёмкость изображения в байтах (LSB, RGB)"""
    total_bits = image.width * image.height * 3
    return (total_bits - 32) // 8


def embed_data(image: Image.Image, payload: bytes) -> Image.Image:
    """Внедряет данные в младшие биты пикселей изображения"""
    img_array = np.array(image)
    payload_with_len = len(payload).to_bytes(4, byteorder='big') + payload
    
    capacity = get_image_capacity(image)
    if len(payload_with_len) > capacity:
        raise ValueError(
            f"Данные ({len(payload_with_len)} байт) не помещаются в изображение "
            f"(ёмкость: {capacity} байт). Используйте изображение большего размера."
        )
    
    img_array = img_array & 0xFE
    bits = np.unpackbits(np.frombuffer(payload_with_len, dtype=np.uint8))
    flat = img_array.flatten()
    flat[:len(bits)] = flat[:len(bits)] | bits
    
    return Image.fromarray(flat.reshape(img_array.shape))


def extract_data(image: Image.Image) -> bytes:
    """Извлекает данные из младших битов изображения"""
    flat = np.array(image).flatten()
    
    len_bits = flat[:32] & 1
    payload_len = int("".join(map(str, len_bits.tolist())), 2)
    
    if payload_len == 0 or payload_len > MAX_PAYLOAD_SIZE:
        raise ValueError(f"Недопустимая длина данных: {payload_len}")
    
    payload_bits = flat[32:32 + payload_len * 8] & 1
    return np.packbits(payload_bits).tobytes()
