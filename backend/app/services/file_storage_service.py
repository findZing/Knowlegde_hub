"""File storage abstraction and local Docker Volume implementation."""

import asyncio
import logging
from abc import ABC, abstractmethod
from pathlib import Path
from uuid import uuid4

from app.core.config import get_settings
from app.core.exceptions import NotFoundError, ValidationError

logger = logging.getLogger(__name__)


class FileStorageBackend(ABC):
    """Abstract storage interface enabling local volume or S3/MinIO backends."""

    @abstractmethod
    async def save_bytes(self, content: bytes, *, subdir: str, extension: str) -> str:
        """Persist raw bytes and return a unique storage key."""

    @abstractmethod
    async def read_bytes(self, storage_key: str) -> bytes:
        """Read raw bytes for a stored key."""

    @abstractmethod
    async def delete_key(self, storage_key: str) -> None:
        """Remove a stored key if it exists."""


class LocalFileStorage(FileStorageBackend):
    """Local filesystem storage backend rooted at `Settings.STORAGE_LOCAL_ROOT`."""

    def __init__(self, root: Path | None = None) -> None:
        self._root_override = root

    @property
    def root(self) -> Path:
        """Resolve root directory dynamically so test settings overrides take effect."""
        base = self._root_override or get_settings().storage_root_path
        return base.resolve()

    def _resolve_safe_path(self, storage_key: str) -> Path:
        """Resolve storage key within root while preventing path traversal."""
        cleaned = storage_key.lstrip("/").strip()
        if not cleaned or ".." in Path(cleaned).parts:
            raise ValidationError("Invalid file storage key.")
        target = (self.root / cleaned).resolve()
        if self.root != target and self.root not in target.parents:
            raise ValidationError("Invalid file storage path outside storage root.")
        return target

    async def save_bytes(self, content: bytes, *, subdir: str, extension: str) -> str:
        """Write binary payload under a random UUID filename off the event loop.

        Args:
            content: Raw file bytes.
            subdir: Logical subdirectory (`sources`, `crawl_assets`, `media`).
            extension: File extension without leading dot.

        Returns:
            str: Generated storage key relative to `STORAGE_LOCAL_ROOT`.
        """
        safe_subdir = "".join(ch for ch in subdir if ch.isalnum() or ch in ("_", "-")) or "files"
        safe_ext = "".join(ch for ch in extension.lower() if ch.isalnum())
        filename = f"{uuid4().hex}.{safe_ext}" if safe_ext else uuid4().hex
        key = f"{safe_subdir}/{filename}"
        dest = self._resolve_safe_path(key)

        def _write() -> None:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(content)

        await asyncio.to_thread(_write)
        return key

    async def read_bytes(self, storage_key: str) -> bytes:
        """Read binary bytes for a storage key off the event loop.

        Args:
            storage_key: Relative key returned by `save_bytes`.

        Returns:
            bytes: File content.

        Raises:
            NotFoundError: If the underlying file is missing.
        """
        target = self._resolve_safe_path(storage_key)

        def _read() -> bytes:
            if not target.is_file():
                raise NotFoundError("Stored file not found on disk.")
            return target.read_bytes()

        return await asyncio.to_thread(_read)

    async def delete_key(self, storage_key: str) -> None:
        """Delete a stored file if present on disk without raising if already absent.

        Args:
            storage_key: Relative key returned by `save_bytes`.
        """
        if not storage_key:
            return
        try:
            target = self._resolve_safe_path(storage_key)
        except ValidationError:
            logger.warning("Refused to delete invalid storage key: %s", storage_key)
            return

        def _unlink() -> None:
            if target.is_file():
                target.unlink()

        await asyncio.to_thread(_unlink)


_storage_backend = LocalFileStorage()


def get_file_storage() -> FileStorageBackend:
    """Return the active FileStorageBackend singleton."""
    return _storage_backend
