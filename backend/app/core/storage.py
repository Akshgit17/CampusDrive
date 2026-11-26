import os
import re
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

from app.core.exceptions import BadRequestException


class StorageProvider(ABC):
    @abstractmethod
    async def save_file(self, content: bytes, filename: str, subfolder: str = "documents") -> str:
        # Saves file bytes and returns the stored file relative path.
        pass

    @abstractmethod
    async def get_file_bytes(self, file_path: str) -> bytes:
        # Retrieves file bytes from storage.
        pass

    @abstractmethod
    async def delete_file(self, file_path: str) -> bool:
        # Deletes file from storage.
        pass


class LocalStorageProvider(StorageProvider):
    def __init__(self, base_directory: Optional[str] = None):
        if base_directory is None:
            # Default to backend/storage/uploads relative to app root
            base_directory = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "storage", "uploads")
        self.base_dir = Path(base_directory).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _sanitize_filename(self, filename: str) -> str:
        # Prevent path traversal and sanitize filename characters
        clean_name = os.path.basename(filename)
        clean_name = re.sub(r"[^\w\.\-]", "_", clean_name)
        if not clean_name:
            clean_name = "upload.bin"
        return clean_name

    def _resolve_safe_path(self, relative_path: str) -> Path:
        target_path = (self.base_dir / relative_path).resolve()
        if not str(target_path).startswith(str(self.base_dir)):
            raise BadRequestException("Invalid file path attempted: directory traversal detected.")
        return target_path

    async def save_file(self, content: bytes, filename: str, subfolder: str = "documents") -> str:
        safe_filename = self._sanitize_filename(filename)
        folder = self.base_dir / subfolder
        folder.mkdir(parents=True, exist_ok=True)

        target_file = folder / safe_filename
        # Avoid clobbering by appending numeric suffix if duplicate
        counter = 1
        stem = target_file.stem
        suffix = target_file.suffix
        while target_file.exists():
            target_file = folder / f"{stem}_{counter}{suffix}"
            counter += 1

        with open(target_file, "wb") as f:
            f.write(content)

        relative_path = str(target_file.relative_to(self.base_dir)).replace("\\", "/")
        return relative_path

    async def get_file_bytes(self, file_path: str) -> bytes:
        safe_path = self._resolve_safe_path(file_path)
        if not safe_path.is_file():
            raise BadRequestException("The requested document was not found on the storage server.")
        with open(safe_path, "rb") as f:
            return f.read()

    async def delete_file(self, file_path: str) -> bool:
        try:
            safe_path = self._resolve_safe_path(file_path)
            if safe_path.is_file():
                safe_path.unlink()
                return True
            return False
        except Exception:
            return False


_storage_instance: Optional[StorageProvider] = None


def get_storage_provider() -> StorageProvider:
    global _storage_instance
    if _storage_instance is None:
        _storage_instance = LocalStorageProvider()
    return _storage_instance