import asyncio
import os
from typing import List
from uuid import UUID

from app.config.database import get_async_database_session
from app.domain.entities.document import DocumentChunk, DocumentStatus
from app.infrastructure.llm.openai_service import OpenAIService
from app.infrastructure.repositories.document_chunk_repository_sqlalchemy import (
    DbDocumentChunkRepository,
)
from app.infrastructure.repositories.document_repository_sqlalchemy import (
    DbDocumentRepository,
)
from app.infrastructure.utils.pdf_extractor import extract_pages
from app.infrastructure.utils.text_splitter import split_pages_into_chunks


def build_chunks(
    file_path: str, document_id: UUID, session_id: UUID
) -> List[DocumentChunk]:
    """Extract pages and split them into chunks (CPU-bound, run in a thread)."""
    pieces = split_pages_into_chunks(
        extract_pages(file_path),
        metadata={
            "document_id": str(document_id),
            "session_id": str(session_id),
        },
    )
    return [
        DocumentChunk(content=p.content, metadata=p.metadata) for p in pieces
    ]


async def process_document_task(
    document_id: UUID, file_path: str, session_id: UUID
):
    """Reads file, chunks, embeds, stores in pgvector, updates status."""

    async_session = get_async_database_session()

    async with async_session() as db:
        repo = DbDocumentRepository(db)
        chunk_repo = DbDocumentChunkRepository(db)
        llm = OpenAIService()

        try:

            await repo.update_status(document_id, DocumentStatus.PROCESSING)

            chunk_entities = await asyncio.to_thread(
                build_chunks, file_path, document_id, session_id
            )
            if not chunk_entities:
                raise ValueError(
                    "No extractable text found (is this a scanned PDF?)"
                )
            chunks = chunk_entities

            embeddings = await llm.embed_documents(
                [c.content for c in chunk_entities]
            )

            await chunk_repo.add_chunks(
                document_id=document_id,
                session_id=session_id,
                chunks=chunk_entities,
                embeddings=embeddings,
            )

            await repo.update_status(
                document_id,
                DocumentStatus.SUCCESS,
                chunk_count=len(chunks),
            )

        except Exception as e:
            await repo.update_status(
                document_id,
                DocumentStatus.FAILED,
                error_message=str(e),
            )
            raise
        finally:
            if os.path.exists(file_path):
                os.remove(file_path)
