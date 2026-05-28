import os
import io
from pathlib import Path
from typing import Optional, BinaryIO
from .config import STORAGE_TYPE, STORAGE_PATH, S3_BUCKET


class StorageService:
    """Service for file storage (disk or S3)"""
    
    def __init__(self):
        self.storage_type = STORAGE_TYPE
        self.storage_path = Path(STORAGE_PATH)
        
        if self.storage_type == "disk":
            self.storage_path.mkdir(parents=True, exist_ok=True)
    
    def save_file(self, file_id: str, content: bytes, filename: str) -> str:
        """Save file and return path/identifier"""
        if self.storage_type == "disk":
            filepath = self.storage_path / f"{file_id}_{filename}"
            with open(filepath, 'wb') as f:
                f.write(content)
            return str(filepath)
        elif self.storage_type == "s3":
            # TODO: Implement S3 storage
            raise NotImplementedError("S3 storage not implemented yet")
        else:
            raise ValueError(f"Unknown storage type: {self.storage_type}")
    
    def get_file(self, file_id: str, filename: str) -> bytes:
        """Retrieve file content"""
        if self.storage_type == "disk":
            filepath = self.storage_path / f"{file_id}_{filename}"
            if not filepath.exists():
                raise FileNotFoundError(f"File not found: {filepath}")
            with open(filepath, 'rb') as f:
                return f.read()
        elif self.storage_type == "s3":
            # TODO: Implement S3 storage
            raise NotImplementedError("S3 storage not implemented yet")
        else:
            raise ValueError(f"Unknown storage type: {self.storage_type}")
    
    def delete_file(self, file_id: str, filename: str) -> bool:
        """Delete file from storage"""
        if self.storage_type == "disk":
            filepath = self.storage_path / f"{file_id}_{filename}"
            if filepath.exists():
                filepath.unlink()
                return True
            return False
        elif self.storage_type == "s3":
            # TODO: Implement S3 storage
            raise NotImplementedError("S3 storage not implemented yet")
        else:
            raise ValueError(f"Unknown storage type: {self.storage_type}")


# Global storage instance
storage = StorageService()
