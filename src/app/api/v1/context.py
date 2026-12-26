import os
from uuid import UUID

from fastapi import APIRouter, File, HTTPException, UploadFile, status

from app.api.dependencies.rag_context.handlers import (
    GetDocumentStatusHandler,
    UploadDocumentHandler,
)
from app.config.settings import get_settings

router = APIRouter(prefix="/rag-context", tags=["rag-context"])

MAX_FILE_NAME_LENGTH = 255
READ_CHUNK_SIZE = 1024 * 1024


def _max_upload_bytes(ext: str) -> int:
    settings = get_settings()
    limit_mb = (
        settings.max_pdf_upload_mb
        if ext == ".pdf"
        else settings.max_txt_upload_mb
    )
    return limit_mb * 1024 * 1024


async def _read_with_limit(file: UploadFile, limit: int) -> bytes:
    """Read the upload in chunks, aborting as soon as it exceeds the limit."""
    content = bytearray()
    while chunk := await file.read(READ_CHUNK_SIZE):
        content.extend(chunk)
        if len(content) > limit:
            raise HTTPException(
                status.HTTP_413_CONTENT_TOO_LARGE,
                f"File exceeds the {limit // (1024 * 1024)} MB limit",
            )
    return bytes(content)


def _validate_content(ext: str, content: bytes) -> None:
    if not content:
        raise HTTPException(400, "File is empty")
    if ext == ".pdf":
        if not content.startswith(b"%PDF"):
            raise HTTPException(400, "File is not a valid PDF")
    else:
        try:
            content.decode("utf-8")
        except UnicodeDecodeError:
            raise HTTPException(400, "Text file must be valid UTF-8")


@router.post("/documents/upload", status_code=status.HTTP_201_CREATED)
async def upload_document(
    handler: UploadDocumentHandler,
    session_id: UUID,
    file: UploadFile = File(...),
):
    file_name = os.path.basename((file.filename or "").replace("\\", "/"))
    if not file_name or len(file_name) > MAX_FILE_NAME_LENGTH:
        raise HTTPException(
            400,
            f"File name must be 1-{MAX_FILE_NAME_LENGTH} characters",
        )

    ext = os.path.splitext(file_name)[1].lower()
    if ext not in {".pdf", ".txt"}:
        raise HTTPException(400, "Only .pdf and .txt files are supported")

    content = await _read_with_limit(file, _max_upload_bytes(ext))
    _validate_content(ext, content)

    return await handler(content, file_name, session_id)


@router.get("/documents/status/{document_id}", status_code=status.HTTP_200_OK)
async def get_document_status(
    document_id: UUID, handler: GetDocumentStatusHandler
):
    return await handler(document_id)
