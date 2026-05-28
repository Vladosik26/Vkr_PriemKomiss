# -*- coding: utf-8 -*-
"""
Автотесты для PDF Crypto-Stego Service
Тестирование криптографии ECC + ChaCha20
"""
import pytest
import io
from PIL import Image
import numpy as np

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization

from app.crypto_service import (
    derive_symmetric_key,
    compute_pdf_hash,
    sign_data,
    verify_signature,
    encrypt_with_ecc_chacha20,
    decrypt_with_ecc_chacha20,
    get_image_capacity,
    embed_data,
    extract_data,
)


class TestECCChaCha20:
    """Тесты гибридного шифрования ECC + ChaCha20"""
    
    def test_key_derivation(self):
        """Тест деривации ключа из общего секрета ECDH"""
        # Генерируем пару ключей
        priv_key1 = ec.generate_private_key(ec.SECP256R1())
        priv_key2 = ec.generate_private_key(ec.SECP256R1())
        
        # Вычисляем общий секрет с обеих сторон
        shared_secret1 = priv_key1.exchange(ec.ECDH(), priv_key2.public_key())
        shared_secret2 = priv_key2.exchange(ec.ECDH(), priv_key1.public_key())
        
        # Общие секреты должны совпадать
        assert shared_secret1 == shared_secret2
        
        # Деривируем ключи
        key1 = derive_symmetric_key(shared_secret1)
        key2 = derive_symmetric_key(shared_secret2)
        
        # Ключи должны совпадать и быть 32 байта
        assert key1 == key2
        assert len(key1) == 32
    
    def test_encrypt_decrypt_roundtrip(self):
        """Тест шифрования/расшифровки данных"""
        # Генерируем ключи
        sender_priv = ec.generate_private_key(ec.SECP256R1())
        recipient_priv = ec.generate_private_key(ec.SECP256R1())
        
        sender_pub = sender_priv.public_key()
        recipient_pub = recipient_priv.public_key()
        
        # Исходные данные
        plaintext = b"Secret PDF data for testing!"
        
        # Шифрование
        encrypted = encrypt_with_ecc_chacha20(
            plaintext,
            recipient_pub,
            sender_priv
        )
        
        # Расшифровка
        decrypted = decrypt_with_ecc_chacha20(
            encrypted,
            recipient_priv,
            sender_pub
        )
        
        # Данные должны совпадать
        assert decrypted == plaintext
    
    def test_different_messages_different_ciphertext(self):
        """Тест что одинаковые сообщения дают разный шифротекст"""
        sender_priv = ec.generate_private_key(ec.SECP256R1())
        recipient_priv = ec.generate_private_key(ec.SECP256R1())
        
        plaintext = b"Same message"
        
        # Шифруем дважды
        enc1 = encrypt_with_ecc_chacha20(plaintext, recipient_priv.public_key(), sender_priv)
        enc2 = encrypt_with_ecc_chacha20(plaintext, recipient_priv.public_key(), sender_priv)
        
        # Шифротексты должны отличаться из-за случайного nonce
        assert enc1["encrypted_data"] != enc2["encrypted_data"]
        assert enc1["nonce"] != enc2["nonce"]


class TestECDSA:
    """Тесты цифровой подписи ECDSA"""
    
    def test_sign_verify_valid(self):
        """Тест корректной подписи и верификации"""
        priv_key = ec.generate_private_key(ec.SECP256R1())
        pub_key = priv_key.public_key()
        
        data = b"Data to sign"
        
        # Подпись
        signature = sign_data(data, priv_key)
        
        # Верификация
        is_valid = verify_signature(data, signature, pub_key)
        
        assert is_valid is True
    
    def test_sign_verify_invalid_data(self):
        """Тест верификации с изменёнными данными"""
        priv_key = ec.generate_private_key(ec.SECP256R1())
        pub_key = priv_key.public_key()
        
        original_data = b"Original data"
        tampered_data = b"Tampered data"
        
        signature = sign_data(original_data, priv_key)
        
        # Верификация с другими данными должна провалиться
        is_valid = verify_signature(tampered_data, signature, pub_key)
        
        assert is_valid is False


class TestSteganography:
    """Тесты стеганографии LSB"""
    
    def test_embed_extract_roundtrip(self):
        """Тест внедрения и извлечения данных"""
        # Создаём тестовое изображение
        img = Image.new('RGB', (100, 100), color='red')
        
        # Данные для внедрения
        payload = b"Secret steganography message!"
        
        # Внедряем
        stego_img = embed_data(img, payload)
        
        # Извлекаем
        extracted = extract_data(stego_img)
        
        assert extracted == payload
    
    def test_capacity_calculation(self):
        """Тест расчёта ёмкости изображения"""
        img = Image.new('RGB', (100, 100))
        
        # Ёмкость = (100 * 100 * 3 - 32) / 8 = (30000 - 32) / 8 = 3746 байт
        capacity = get_image_capacity(img)
        
        assert capacity == 3746
    
    def test_payload_too_large(self):
        """Тест превышения ёмкости"""
        img = Image.new('RGB', (10, 10))  # Маленькое изображение
        
        # Ёмкость = (10 * 10 * 3 - 32) / 8 = (300 - 32) / 8 = 33 байта
        capacity = get_image_capacity(img)
        
        # Пытаемся внедрить больше данных чем ёмкость
        large_payload = b"X" * (capacity + 100)
        
        with pytest.raises(ValueError):
            embed_data(img, large_payload)


class TestPDFHash:
    """Тесты хеширования PDF"""
    
    def test_hash_consistency(self):
        """Тест консистентности хеша"""
        pdf_data = b"%PDF-1.4 test content"
        
        hash1 = compute_pdf_hash(pdf_data)
        hash2 = compute_pdf_hash(pdf_data)
        
        assert hash1 == hash2
        assert len(hash1) == 32  # SHA-256 = 32 байта
    
    def test_hash_uniqueness(self):
        """Тест уникальности хеша для разных данных"""
        data1 = b"PDF content 1"
        data2 = b"PDF content 2"
        
        hash1 = compute_pdf_hash(data1)
        hash2 = compute_pdf_hash(data2)
        
        assert hash1 != hash2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
