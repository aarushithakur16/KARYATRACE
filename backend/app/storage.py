"""Evidence file storage abstraction (local disk with cloud-ready interface)."""

from __future__ import annotations

import hashlib
import os
import re
import secrets
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Tuple

from fastapi import HTTPException, UploadFile, status

from app.config import settings

ALLOWED_CONTENT_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "application/pdf": ".pdf",
}

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".pdf"}


def _sanitize_filename(filename: str) -> str:
    base = os.path.basename(filename or "evidence")
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return cleaned[:120] or "evidence"


class StorageBackend(ABC):
    name: str

    @abstractmethod
    def save(self, data: bytes, extension: str) -> str:
        """Persist bytes and return the stored object identifier/filename."""

    @abstractmethod
    def load_path(self, stored_filename: str) -> Path:
        """Return a readable local path (or raise if missing)."""

    @abstractmethod
    def delete(self, stored_filename: str) -> None:
        """Remove a stored object."""


class LocalStorageBackend(StorageBackend):
    name = "local"

    def __init__(self, base_dir: str):
        self.base_dir = Path(base_dir).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def save(self, data: bytes, extension: str) -> str:
        safe_ext = extension.lower() if extension.lower() in ALLOWED_EXTENSIONS else ".bin"
        stored_name = f"{secrets.token_hex(16)}{safe_ext}"
        target = (self.base_dir / stored_name).resolve()
        if target.parent != self.base_dir:
            raise HTTPException(status_code=400, detail="Invalid storage path.")
        target.write_bytes(data)
        return stored_name

    def load_path(self, stored_filename: str) -> Path:
        safe_name = os.path.basename(stored_filename)
        target = (self.base_dir / safe_name).resolve()
        if target.parent != self.base_dir or not target.exists():
            raise HTTPException(status_code=404, detail="Evidence file not found on storage.")
        return target

    def delete(self, stored_filename: str) -> None:
        safe_name = os.path.basename(stored_filename)
        target = (self.base_dir / safe_name).resolve()
        if target.parent == self.base_dir and target.exists():
            target.unlink()


def get_storage() -> StorageBackend:
    backend = settings.STORAGE_BACKEND.lower()
    if backend == "local":
        return LocalStorageBackend(settings.UPLOAD_DIR)
    raise NotImplementedError(
        f"Storage backend '{backend}' is reserved for future cloud integration (S3/GCS). Use 'local'."
    )


async def validate_and_save_upload(upload: UploadFile) -> Tuple[str, str, str, int, str]:
    """Validate file type and size, compute SHA-256 checksum, and save to storage.

    Returns: (original_filename, stored_filename, content_type, file_size_bytes, sha256_checksum)
    """
    content_type = (upload.content_type or "").lower()
    original_name = _sanitize_filename(upload.filename or "upload")
    ext = Path(original_name).suffix.lower()

    if content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type. Allowed: JPEG, PNG, WebP, or PDF.",
        )
    if ext and ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file extension. Allowed: .jpg, .jpeg, .png, .webp, .pdf.",
        )

    data = await upload.read(settings.max_upload_bytes + 1)
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum size limit of {settings.MAX_UPLOAD_MB} MB.",
        )

    # Verify magic bytes for JPEG/PNG/PDF/WebP to avoid spoofed content-types
    if content_type == "image/jpeg" and not data.startswith(b"\xff\xd8\xff"):
        raise HTTPException(status_code=400, detail="File content does not match JPEG format.")
    if content_type == "image/png" and not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise HTTPException(status_code=400, detail="File content does not match PNG format.")
    if content_type == "image/webp" and not (data.startswith(b"RIFF") and data[8:12] == b"WEBP"):
        raise HTTPException(status_code=400, detail="File content does not match WebP format.")
    if content_type == "application/pdf" and not data.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="File content does not match PDF format.")

    sha256_hex = hashlib.sha256(data).hexdigest()
    storage_ext = ALLOWED_CONTENT_TYPES[content_type]
    stored_filename = get_storage().save(data, storage_ext)
    return original_name, stored_filename, content_type, len(data), sha256_hex
