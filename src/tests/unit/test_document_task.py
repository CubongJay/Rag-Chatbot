from unittest.mock import AsyncMock, MagicMock, Mock, patch
from uuid import uuid4

import pytest

from app.domain.entities.document import DocumentStatus
from app.infrastructure.utils import text_splitter
from app.tasks import documents


def test_build_chunks_makes_page_aware_chunk_entities(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("Sentence number one is here. " * 40, encoding="utf-8")
    document_id, session_id = uuid4(), uuid4()
    settings = Mock(chunk_size_tokens=40, chunk_overlap_tokens=5)

    with patch.object(text_splitter, "get_settings", return_value=settings):
        chunks = documents.build_chunks(str(path), document_id, session_id)

    assert len(chunks) > 1
    assert [c.metadata["chunk_index"] for c in chunks] == list(
        range(len(chunks))
    )
    assert all(c.metadata["page_number"] is None for c in chunks)
    assert chunks[0].metadata["document_id"] == str(document_id)
    assert chunks[0].metadata["session_id"] == str(session_id)


@pytest.mark.asyncio
async def test_document_without_extractable_text_is_marked_failed():
    repo = AsyncMock()
    session_factory = MagicMock()
    with (
        patch.object(
            documents,
            "get_async_database_session",
            return_value=session_factory,
        ),
        patch.object(documents, "DbDocumentRepository", return_value=repo),
        patch.object(documents, "DbDocumentChunkRepository"),
        patch.object(documents, "OpenAIService"),
        patch.object(documents, "build_chunks", return_value=[]),
    ):
        with pytest.raises(ValueError):
            await documents.process_document_task(uuid4(), "scan.pdf", uuid4())

    statuses = [call.args[1] for call in repo.update_status.call_args_list]
    assert statuses == [DocumentStatus.PROCESSING, DocumentStatus.FAILED]
    failed = repo.update_status.call_args_list[-1]
    assert "No extractable text" in failed.kwargs["error_message"]
