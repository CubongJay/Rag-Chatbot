import os
from abc import ABC, abstractmethod
from uuid import UUID


def document_storage_key(
    session_id: UUID, document_id: UUID, file_name: str
) -> str:
    """Where a document's original is kept, rebuildable from known ids."""
    ext = os.path.splitext(file_name)[1].lower()
    return f"documents/{session_id}/{document_id}{ext}"


class FileStorage(ABC):
    """Abstract interface for durable storage of uploaded files."""

    @abstractmethod
    async def save(self, key: str, content: bytes, content_type: str) -> None:
        """Store a file under a key. Fails if the key already exists."""
        pass

    @abstractmethod
    async def delete(self, key: str) -> None:
        """Remove a stored file."""
        pass
