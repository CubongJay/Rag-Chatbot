import os
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

with patch.dict(
    os.environ,
    {
        "DATABASE_URL": "sqlite+aiosqlite:///:memory:",
        "SECRET_KEY": "test-secret",
        "API_KEY": "test-key",
        "ENCRYPTION_KEY": "tLKcezNbbYKFOZdB_yt1GBwiVLJqz2jQ6JxIURtGSnI=",
        "AZURE_INFERENCE_URL": "test-azure-url",
        "AZURE_INFERENCE_CREDENTIAL": "test-azure-credential",
    },
):
    from app.domain.citations import REFUSAL_PHRASE
    from app.domain.entities.document import DocumentChunk
    from app.usecases.generate_ai_response import GenerateAIResponseUseCase


pytestmark = pytest.mark.asyncio


def _chunk(i):
    return DocumentChunk(
        content=f"passage {i}",
        metadata={
            "document_id": f"doc-{i}",
            "file_name": "solar.pdf",
            "page_number": i,
            "chunk_index": i,
        },
    )


@pytest.fixture
def make_use_case():
    def _make(classification, answer, chunks):
        message_repo = AsyncMock()
        message_repo.get_by_session_id.return_value = []
        message_repo.save.side_effect = lambda message: message
        session_repo = AsyncMock()
        llm = AsyncMock()
        llm.classify_query.return_value = classification
        llm.embed_query.return_value = [0.1, 0.2]
        llm.generate_response.return_value = answer
        chunk_repo = AsyncMock()
        chunk_repo.retrieve_similar_chunks.return_value = chunks
        langfuse = MagicMock()
        with (
            patch(
                "app.usecases.generate_ai_response.get_client",
                return_value=langfuse,
            ),
            patch("app.usecases.generate_ai_response.CallbackHandler"),
        ):
            use_case = GenerateAIResponseUseCase(
                message_repo, session_repo, llm, chunk_repo
            )
        return use_case, llm, langfuse

    return _make


async def test_numbered_context_is_sent_and_only_cited_sources_saved(
    make_use_case,
):
    use_case, llm, langfuse = make_use_case(
        "document", "Jupiter is huge [2].", [_chunk(1), _chunk(2), _chunk(3)]
    )

    message = await use_case.execute(uuid4(), "How big is Jupiter?")

    context = llm.generate_response.call_args.kwargs["context"]
    assert "[1] (solar.pdf, p.1)\npassage 1" in context
    assert "[3] (solar.pdf, p.3)\npassage 3" in context
    assert message.content == "Jupiter is huge [1]."
    assert message.citations == [
        {
            "document_id": "doc-2",
            "file_name": "solar.pdf",
            "page": 2,
            "chunk_index": 2,
            "snippet": "passage 2",
        }
    ]

    span = langfuse.start_as_current_observation.return_value.__enter__
    updates = [c.kwargs for c in span.return_value.update.call_args_list]
    retrieved = next(
        u for u in updates if "chunks_found" in u.get("metadata", {})
    )
    assert retrieved["output"][1] == {
        "content": "passage 2",
        "file_name": "solar.pdf",
        "page": 2,
        "chunk_index": 2,
    }
    cited = next(u for u in updates if "cited_count" in u.get("metadata", {}))
    assert cited["output"] == message.citations
    assert cited["metadata"] == {
        "retrieved_count": 3,
        "cited_count": 1,
        "markers_found": [2],
        "used_fallback": False,
    }


async def test_refusal_saves_no_citations(make_use_case):
    use_case, _, _ = make_use_case("document", REFUSAL_PHRASE, [_chunk(1)])
    message = await use_case.execute(uuid4(), "What is the meaning of life?")
    assert message.citations == []


async def test_conversational_reply_has_no_context_and_no_citations(
    make_use_case,
):
    use_case, llm, _ = make_use_case("conversational", "Hello!", [_chunk(1)])

    message = await use_case.execute(uuid4(), "hi")

    assert "context" not in llm.generate_response.call_args.kwargs
    assert message.citations == []


async def test_uncited_answer_is_traced_as_a_fallback(make_use_case):
    use_case, _, langfuse = make_use_case(
        "document", "A confident answer.", [_chunk(1), _chunk(2)]
    )

    message = await use_case.execute(uuid4(), "Tell me something")

    span = langfuse.start_as_current_observation.return_value.__enter__
    updates = [c.kwargs for c in span.return_value.update.call_args_list]
    cited = next(u for u in updates if "cited_count" in u.get("metadata", {}))
    assert len(message.citations) == 2
    assert cited["metadata"]["markers_found"] == []
    assert cited["metadata"]["used_fallback"] is True


async def test_markers_are_renumbered_in_the_saved_message(make_use_case):
    use_case, _, _ = make_use_case(
        "document",
        "Jupiter is huge [3]. Saturn has rings [1].",
        [_chunk(1), _chunk(2), _chunk(3)],
    )

    message = await use_case.execute(uuid4(), "Compare the planets")

    assert message.content == "Jupiter is huge [1]. Saturn has rings [2]."
    assert [c["document_id"] for c in message.citations] == ["doc-3", "doc-1"]
