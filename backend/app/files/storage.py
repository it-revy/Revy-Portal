import os
import shutil
from abc import ABC, abstractmethod
from typing import BinaryIO
from app.core.config import settings


class BaseStorageProvider(ABC):
    @abstractmethod
    def save_file(self, file_content: BinaryIO, file_path: str) -> str:
        pass

    @abstractmethod
    def get_file(self, file_path: str) -> bytes:
        pass

    @abstractmethod
    def delete_file(self, file_path: str) -> bool:
        pass


class LocalStorageProvider(BaseStorageProvider):
    def __init__(self, base_dir: str = "uploads"):
        self.base_dir = base_dir
        os.makedirs(self.base_dir, exist_ok=True)

    def _resolve_safe_path(self, file_path: str) -> str:
        """Resolve file_path strictly inside base_dir, rejecting traversal or absolute paths."""
        if not file_path or not isinstance(file_path, str) or not file_path.strip() or "\x00" in file_path:
            raise ValueError("Invalid storage file path.")
        if file_path.startswith(("/", "\\")) or os.path.isabs(file_path) or os.path.splitdrive(file_path)[0]:
            raise ValueError("Absolute storage file paths are prohibited.")
        clean_rel = file_path.replace("\\", "/")
        base_real = os.path.realpath(self.base_dir)
        target_real = os.path.realpath(os.path.join(base_real, clean_rel))
        if os.path.commonpath([base_real, target_real]) != base_real or target_real == base_real:
            raise ValueError("Path traversal outside storage directory is prohibited.")
        return target_real

    def save_file(self, file_content: BinaryIO, file_path: str) -> str:
        full_path = self._resolve_safe_path(file_path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, "wb") as f:
            shutil.copyfileobj(file_content, f)
        return full_path

    def get_file(self, file_path: str) -> bytes:
        full_path = self._resolve_safe_path(file_path)
        with open(full_path, "rb") as f:
            return f.read()

    def delete_file(self, file_path: str) -> bool:
        full_path = self._resolve_safe_path(file_path)
        if os.path.exists(full_path):
            os.remove(full_path)
            return True
        return False


class AzureBlobStorageProvider(BaseStorageProvider):
    def __init__(self, connection_string: str, container_name: str):
        self.connection_string = connection_string
        self.container_name = container_name

    def save_file(self, file_content: BinaryIO, file_path: str) -> str:
        raise NotImplementedError("AzureBlobStorageProvider is not implemented; configure LocalStorageProvider or implement Azure SDK upload.")

    def get_file(self, file_path: str) -> bytes:
        raise NotImplementedError("AzureBlobStorageProvider is not implemented.")

    def delete_file(self, file_path: str) -> bool:
        raise NotImplementedError("AzureBlobStorageProvider is not implemented.")


def get_storage_provider() -> BaseStorageProvider:
    if settings.AZURE_STORAGE_CONNECTION_STRING:
        return AzureBlobStorageProvider(
            settings.AZURE_STORAGE_CONNECTION_STRING,
            settings.AZURE_STORAGE_CONTAINER
        )
    return LocalStorageProvider()
