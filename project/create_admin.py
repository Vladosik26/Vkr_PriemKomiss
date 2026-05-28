#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт для создания первого администратора системы
Запуск: python create_admin.py
"""
import asyncio
import os
import sys

# Добавляем путь к приложению
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'project'))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select

from app.database import Base, get_db
from app.models import User, UserStatus
from app.auth import hash_password, generate_ecc_keypair, serialize_public_key, encrypt_passport_data


async def create_admin():
    """Создаёт первого администратора"""
    
    # Получаем параметры подключения из переменных окружения
    database_url = os.environ.get(
        "DATABASE_URL",
        "sqlite+aiosqlite:///./admission_office.db"
    )
    
    engine = create_async_engine(database_url, echo=False)
    
    # Создаём таблицы
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    print("=" * 60)
    print("СОЗДАНИЕ АДМИНИСТРАТОРА ПРИЁМНОЙ КОМИССИИ")
    print("=" * 60)
    
    # Ввод данных администратора
    print("\nВведите данные для создания аккаунта администратора:")
    print("(эти данные понадобятся для входа в систему)")
    
    user_id = input("\nЛогин администратора: ").strip()
    if not user_id:
        print("Ошибка: логин не может быть пустым")
        return
    
    password = input("Пароль: ").strip()
    if len(password) < 6:
        print("Ошибка: пароль должен быть не менее 6 символов")
        return
    
    last_name = input("Фамилия: ").strip()
    first_name = input("Имя: ").strip()
    middle_name = input("Отчество (необязательно): ").strip() or None
    
    passport_series = input("Серия паспорта (4 цифры): ").strip()
    passport_number = input("Номер паспорта (6 цифр): ").strip()
    
    if not (len(passport_series) == 4 and passport_series.isdigit()):
        print("Ошибка: серия паспорта должна содержать 4 цифры")
        return
    
    if not (len(passport_number) == 6 and passport_number.isdigit()):
        print("Ошибка: номер паспорта должен содержать 6 цифр")
        return
    
    async with async_session() as db:
        # Проверяем, есть ли уже администраторы
        result = await db.execute(select(User).where(User.is_admin == True))
        existing_admins = result.scalars().all()
        
        if existing_admins:
            print(f"\n⚠️  В системе уже есть {len(existing_admins)} администратор(ов):")
            for admin in existing_admins:
                print(f"   - {admin.user_id} ({admin.last_name} {admin.first_name})")
            
            confirm = input("\nПродолжить создание ещё одного администратора? (y/n): ").strip().lower()
            if confirm != 'y':
                print("Отменено.")
                return
        
        # Проверяем, нет ли пользователя с таким логином
        result = await db.execute(select(User).where(User.user_id == user_id))
        existing_user = result.scalar_one_or_none()
        
        if existing_user:
            print(f"\nОшибка: пользователь с логином '{user_id}' уже существует")
            return
        
        # Генерируем ключи ECC
        priv_key, pub_key = generate_ecc_keypair()
        
        # Шифруем паспортные данные
        passport_series_encrypted = encrypt_passport_data(passport_series)
        passport_number_encrypted = encrypt_passport_data(passport_number)
        
        # Создаём пользователя со статусом ACTIVE и флагом is_admin
        user = User(
            user_id=user_id,
            password_hash=hash_password(password),
            public_key_pem=serialize_public_key(pub_key),
            last_name=last_name,
            first_name=first_name,
            middle_name=middle_name,
            passport_series_encrypted=passport_series_encrypted,
            passport_number_encrypted=passport_number_encrypted,
            status=UserStatus.ACTIVE,  # Администратор сразу активен
            is_admin=True
        )
        
        db.add(user)
        await db.commit()
        
        print("\n" + "=" * 60)
        print("✅ АДМИНИСТРАТОР УСПЕШНО СОЗДАН!")
        print("=" * 60)
        print(f"\nЛогин: {user_id}")
        print(f"ФИО: {last_name} {first_name} {middle_name or ''}")
        print("\nТеперь вы можете войти в систему как администратор и")
        print("подтверждать заявки новых пользователей.")
        print("\nДля входа используйте:")
        print(f"  - Фамилия: {last_name}")
        print(f"  - Серия паспорта: {passport_series}")
        print(f"  - Номер паспорта: {passport_number}")
        print(f"  - Пароль: [ваш пароль]")
        print("\n" + "=" * 60)


if __name__ == "__main__":
    asyncio.run(create_admin())
