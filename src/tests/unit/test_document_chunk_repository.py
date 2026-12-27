from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from sqlalchemy.dialects import postgresql

from app.domain.entities.document import DocumentChunk
from app.infrastructure.db.models import DocumentChunk as DocumentChunkModel
from app.infrastructure.repositories.document_chunk_repository_sqlalchemy import (
    DbDocumentChunkRepository,
)


def _model(page_number=4):
    return DocumentChunkModel(
        id=uuid4(),
        document_id=uuid4(),
        session_id=uuid4(),
        content="Jupiter passage",
        chunk_index=2,
        page_number=page_number,
    )


def test_to_domain_entity_carries_page_and_file_name():
    model = _model()
    entity = DbDocumentChunkRepository(Mock())._to_domain_entity(
        model, "solar.pdf"
    )
    assert entity.metadata == {
        "document_id": str(model.document_id),
        "session_id": str(model.session_id),
        "chunk_index": 2,
        "page_number": 4,
        "file_name": "solar.pdf",
    }


def test_to_domain_entity_without_file_name_or_page():
    entity = DbDocumentChunkRepository(Mock())._to_domain_entity(
        _model(page_number=None)
    )
    assert entity.metadata["page_number"] is None
    assert entity.metadata["file_name"] is None


@pytest.mark.asyncio
async def test_add_chunks_stores_page_numbers():
    session = Mock()
    session.commit = AsyncMock()
    chunks = [
        DocumentChunk("a", {"chunk_index": 0, "page_number": 1}),
        DocumentChunk("b", {"chunk_index": 1, "page_number": None}),
    ]

    await DbDocumentChunkRepository(session).add_chunks(
        uuid4(), uuid4(), chunks, [[0.1], [0.2]]
    )

    saved = session.add_all.call_args.args[0]
    assert [m.page_number for m in saved] == [1, None]


@pytest.mark.asyncio
async def test_retrieval_joins_documents_and_returns_provenance():
    model = _model()
    result = Mock()
    result.all.return_value = [(model, "solar.pdf")]
    session = Mock()
    session.execute = AsyncMock(return_value=result)

    chunks = await DbDocumentChunkRepository(session).retrieve_similar_chunks(
        uuid4(), [0.1] * 1536, "jupiter", k=3
    )

    stmt = session.execute.call_args.args[0]
    sql = str(stmt.compile(dialect=postgresql.dialect()))
    assert (
        "JOIN documents ON documents.id = document_chunks.document_id" in sql
    )
    assert chunks[0].metadata["file_name"] == "solar.pdf"
    assert chunks[0].metadata["page_number"] == 4
