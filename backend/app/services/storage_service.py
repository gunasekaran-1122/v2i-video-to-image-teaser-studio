import uuid
from pathlib import Path

from fastapi import UploadFile

from app.core.config import settings


class StorageError(Exception):
    pass


class StorageService:
    def __init__(self, root: Path | None = None) -> None:
        self.root = (root or settings.storage_root).resolve()

    def save_upload(self, owner_id: uuid.UUID, upload: UploadFile, data: bytes) -> tuple[str, Path]:
        owner_dir = self.root / "videos" / str(owner_id)
        owner_dir.mkdir(parents=True, exist_ok=True)
        key = f"videos/{owner_id}/{uuid.uuid4()}-{Path(upload.filename or 'video').name}"
        path = self.root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            path.write_bytes(data)
        except OSError as exc:
            raise StorageError("Could not store uploaded file") from exc
        return key, path

    def save_generated(self, owner_id: uuid.UUID, category: str, suffix: str, data: bytes) -> str:
        key = f"{category}/{owner_id}/{uuid.uuid4()}.{suffix}"
        path = self.root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            path.write_bytes(data)
        except OSError as exc:
            raise StorageError("Could not store generated file") from exc
        return key

    def resolve(self, storage_key: str) -> Path:
        path = (self.root / storage_key).resolve()
        if self.root not in path.parents:
            raise StorageError("Invalid storage key")
        return path

    def delete(self, storage_key: str) -> None:
        path = self.resolve(storage_key)
        if path.is_file():
            path.unlink()
