from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4

import pytest

from app.domain.entities.message import Message, MessageType
from app.infrastructure.db.models import Message as MessageModel
from app.infrastructure.repositories import message_repository_sqlalchemy
from app.infrastructure.repositories.message_repository_sqlalchemy import (
    DbMessageRepository,
)


class FakeEncryption:
    def encrypt(self, text):
        return f"enc:{text}"

    def decrypt(self, text):
        assert text.startswith("enc:")
        return text[len("enc:") :]


@pytest.fixture
def repo():
    session = Mock()
    session.commit = AsyncMock()
    session.refresh = AsyncMock()
    with patch.object(
        message_repository_sqlalchemy,
        "EncryptionService",
        return_value=FakeEncryption(),
    ):
        yield DbMessageRepository(session), session


def _citation(snippet="In proof-of-work, miners compete…"):
    return {
        "document_id": "doc-1",
        "file_name": "solar.pdf",
        "page": 7,
        "chunk_index": 12,
        "snippet": snippet,
    }


def _message(citations):
    return Message(
        session_id=uuid4(),
        sender="assistant",
        content="Answer [1].",
        message_type=MessageType.ASSISTANT,
        citations=citations,
    )


@pytest.mark.asyncio
async def test_snippets_are_encrypted_in_the_stored_row(repo):
    repository, session = repo
    message = _message([_citation()])

    await repository.save(message)

    stored = session.add.call_args.args[0]
    assert (
        stored.citations[0]["snippet"]
        == "enc:In proof-of-work, miners compete…"
    )
    assert stored.citations[0]["file_name"] == "solar.pdf"
    assert stored.citations[0]["page"] == 7
    assert stored.content == "enc:Answer [1]."


@pytest.mark.asyncio
async def test_saving_does_not_change_the_domain_message(repo):
    repository, _ = repo
    message = _message([_citation()])

    saved = await repository.save(message)

    assert (
        message.citations[0]["snippet"] == "In proof-of-work, miners compete…"
    )
    assert saved.citations[0]["snippet"] == "In proof-of-work, miners compete…"


def test_reading_decrypts_snippets_and_keeps_legacy_citations():
    legacy = {"document_id": "old", "file_name": "old.pdf", "page": None}
    row = MessageModel(
        id=uuid4(),
        session_id=uuid4(),
        sender="assistant",
        content="enc:Answer",
        message_type="assistant",
        timestamp=1,
        citations=[_citation("enc:the passage"), legacy],
    )
    with patch.object(
        message_repository_sqlalchemy,
        "EncryptionService",
        return_value=FakeEncryption(),
    ):
        entity = DbMessageRepository(Mock())._to_domain_entity(row)

    assert entity.citations[0]["snippet"] == "the passage"
    assert entity.citations[1] == legacy


@pytest.mark.parametrize("citations", [None, []])
@pytest.mark.asyncio
async def test_missing_or_empty_citations_are_stored_as_given(repo, citations):
    repository, session = repo

    await repository.save(_message(citations))

    assert session.add.call_args.args[0].citations == citations


@pytest.mark.asyncio
async def test_citation_without_a_snippet_is_left_alone(repo):
    repository, session = repo
    citation = {k: v for k, v in _citation().items() if k != "snippet"}

    await repository.save(_message([citation]))

    assert session.add.call_args.args[0].citations == [citation]
