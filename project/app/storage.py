# -*- coding: utf-8 -*-
"""
Работа с файловым хранилищем (локальное или S3)
"""
import os
import uuid
from pathlib import Path
from typing import Optional, BinaryIO

from app.config import get_settings

settings = get_settings()


class StorageService:
    """Сервис для работы с файловым хранилищем"""
    
    def __init__(self):
        self.storage_type = settings.STORAGE_TYPE
        self.storage_path = Path(settings.STORAGE_PATH)
        
        if self.storage_type == "local":
            self.storage_path.mkdir(parents=True, exist_ok=True)
    
    def save_file(self, data: bytes, filename: Optional[str] = None) -> str:
        """
        Сохраняет файл в хранилище
        
        Args:
            data: Байты файла
            filename: Опциональное имя файла
        
        Returns:
            Путь к сохранённому файлу или идентификатор
        """
        if self.storage_type == "local":
            return self._save_local(data, filename)
        elif self.storage_type == "s3":
            return self._save_s3(data, filename)
        else:
            raise ValueError(f"Неподдерживаемый тип хранилища: {self.storage_type}")
    
    def _save_local(self, data: bytes, filename: Optional[str] = None) -> str:
        """Сохраняет файл локально"""
        if filename is None:
            filename = f"{uuid.uuid4().hex}"
        
        file_path = self.storage_path / filename
        
        with open(file_path, 'wb') as f:
            f.write(data)
        
        return str(file_path)
    
    def _save_s3(self, data: bytes, filename: Optional[str] = None) -> str:
        """Сохраняет файл в S3"""
        # TODO: Реализовать загрузку в S3 при необходимости
        # Для этого нужно установить boto3 и настроить клиент
        raise NotImplementedError("S3 хранилище ещё не реализовано")
    
    def get_file(self, file_path: str) -> bytes:
        """
        Получает файл из хранилища
        
        Args:
            file_path: Путь к файлу или идентификатор
        
        Returns:
            Байты файла
        """
        if self.storage_type == "local":
            return self._get_local(file_path)
        elif self.storage_type == "s3":
            return self._get_s3(file_path)
        else:
            raise ValueError(f"Неподдерживаемый тип хранилища: {self.storage_type}")
    
    def _get_local(self, file_path: str) -> bytes:
        """Получает файл локально"""
        with open(file_path, 'rb') as f:
            return f.read()
    
    def _get_s3(self, file_path: str) -> bytes:
        """Получает файл из S3"""
        raise NotImplementedError("S3 хранилище ещё не реализовано")
    
    def delete_file(self, file_path: str) -> bool:
        """
        Удаляет файл из хранилища
        
        Args:
            file_path: Путь к файлу или идентификатор
        
        Returns:
            True если файл удалён
        """
        if self.storage_type == "local":
            return self._delete_local(file_path)
        elif self.storage_type == "s3":
            return self._delete_s3(file_path)
        else:
            raise ValueError(f"Неподдерживаемый тип хранилища: {self.storage_type}")
    
    def _delete_local(self, file_path: str) -> bool:
        """Удаляет файл локально"""
        path = Path(file_path)
        if path.exists():
            path.unlink()
            return True
        return False
    
    def _delete_s3(self, file_path: str) -> bool:
        """Удаляет файл из S3"""
        raise NotImplementedError("S3 хранилище ещё не реализовано")


# Глобальный экземпляр сервиса
storage_service = StorageService()
