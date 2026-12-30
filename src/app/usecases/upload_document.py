import logging
import os
import uuid
from dataclasses import dataclass
from typing import Optional
from uuid import UUID

from app.domain.entities.document import DocumentRecord, DocumentStatus
from app.domain.interfaces.document_repository import DocumentRepository
from app.domain.interfaces.file_storage import (
    FileStorage,
    document_storage_key,
)
from app.errors.errors import ExternalServiceError

logger = logging.getLogger(__name__)

UPLOAD_DIR = os.getenv("UPLOAD_DIR", "uploads")

CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".txt": "text/plain; charset=utf-8",
}


@dataclass
class UploadDocumentResponse:
    document_id: UUID
    file_path: str
    status: str


class UploadDocumentUseCase:
    """Keeps the original, saves a working copy and creates a PENDING record."""

    def __init__(
        self,
        document_repo: DocumentRepository,
        file_storage: Optional[FileStorage] = None,
    ):
        self.document_repo = document_repo
        self.file_storage = file_storage

    async def execute(
        self, file_content: bytes, file_name: str, session_id: UUID
    ) -> UploadDocumentResponse:
        document_id = uuid.uuid4()
        ext = os.path.splitext(file_name)[1].lower()
        file_path = os.path.join(UPLOAD_DIR, f"{document_id}{ext}")

        storage_key = await self._keep_original(
            document_storage_key(session_id, document_id, file_name),
            file_content,
            CONTENT_TYPES.get(ext, "application/octet-stream"),
        )

        try:
            os.makedirs(UPLOAD_DIR, exist_ok=True)
            with open(file_path, "wb") as f:
                f.write(file_content)

            document = DocumentRecord(
                id=document_id,
                session_id=session_id,
                file_name=file_name,
                file_path=file_path,
                status=DocumentStatus.PENDING,
                chunk_count=0,
                error_message=None,
            )
            saved = await self.document_repo.save(document)
        except Exception:
            if os.path.exists(file_path):
                os.remove(file_path)
            await self._discard_original(storage_key)
            raise

        return UploadDocumentResponse(
            document_id=saved.id,
            file_path=saved.file_path,
            status=saved.status.value,
        )

    async def _keep_original(
        self, key: str, content: bytes, content_type: str
    ) -> Optional[str]:
        """Save the original; return its key, or None if storage is off."""
        if self.file_storage is None:
            logger.warning(
                "File storage is not configured; the original is not kept"
            )
            return None
        try:
            await self.file_storage.save(key, content, content_type)
        except Exception:
            logger.exception("Could not store the original at %s", key)
            raise ExternalServiceError(
                "Blob storage", "could not store the uploaded file"
            )
        return key

    async def _discard_original(self, key: Optional[str]) -> None:
        if key is None or self.file_storage is None:
            return
        try:
            await self.file_storage.delete(key)
        except Exception:
            logger.warning(
                "Could not remove the original at %s", key, exc_info=True
            )
