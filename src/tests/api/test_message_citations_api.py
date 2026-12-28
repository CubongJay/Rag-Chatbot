import os
import sys
from datetime import datetime
from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

sys.path.insert(
    0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))
)

with patch.dict(
    os.environ,
    {
        "DATABASE_URL": "sqlite+aiosqlite:///:memory:",
        "SECRET_KEY": "test-secret",
        "API_KEY": "test-key",
        "ENCRYPTION_KEY": "tLKcezNbbYKFOZdB_yt1GBwiVLJqz2jQ6JxIURtGSnI=",
        "OPENAI_API_KEY": "test-openai-key",
        "AZURE_INFERENCE_URL": "test-azure-url",
        "AZURE_INFERENCE_CREDENTIAL": "test-azure-credential",
    },
):
    sys.modules["langchain_core"] = Mock()
    sys.modules["langchain_core.messages"] = Mock()
    sys.modules["langchain_openai"] = Mock()
    sys.modules["langchain_openai.chat_models"] = Mock()
    sys.modules["langchain_azure_ai.chat_models"] = Mock()
    sys.modules["langfuse"] = Mock()
    sys.modules["langfuse.langchain"] = Mock()

    from app.domain.entities.message import Message, MessageType
    from app.main import app

HEADERS = {"X-API-Key": "test-key"}
CITATION = {
    "document_id": str(uuid4()),
    "file_name": "solar.pdf",
    "page": 7,
    "chunk_index": 12,
    "snippet": "In proof-of-work, miners compete to solve…",
}
LEGACY_CITATION = {
    "document_id": str(uuid4()),
    "file_name": "old.pdf",
    "page": None,
    "chunk_index": 3,
}


def _message(session_id, message_type, citations):
    return Message(
        session_id=session_id,
        sender=message_type.value,
        content="text",
        message_type=message_type,
        created_at=datetime.now(),
        updated_at=datetime.now(),
        citations=citations,
    )


@pytest.fixture
def client():
    return TestClient(app)


def test_post_returns_citations_on_the_assistant_message(client):
    session_id = uuid4()
    with (
        patch(
            "app.usecases.create_message.CreateMessageUseCase.execute",
            new=AsyncMock(
                return_value=_message(session_id, MessageType.USER, None)
            ),
        ),
        patch(
            "app.usecases.generate_ai_response.GenerateAIResponseUseCase.execute",
            new=AsyncMock(
                return_value=_message(
                    session_id, MessageType.ASSISTANT, [CITATION]
                )
            ),
        ),
    ):
        response = client.post(
            f"/sessions/{session_id}/messages/",
            json={"content": "Hi", "sender": "user", "message_type": "user"},
            headers=HEADERS,
        )

    assert response.status_code == 201
    body = response.json()
    assert body["assistant_message"]["citations"] == [CITATION]
    assert body["user_message"]["citations"] == []


def test_history_returns_citations_and_empty_list_for_old_messages(client):
    session_id = uuid4()
    messages = [
        _message(session_id, MessageType.ASSISTANT, [CITATION]),
        _message(session_id, MessageType.ASSISTANT, None),
    ]
    with (
        patch(
            "app.usecases.get_messages.GetMessagesUseCase.execute_by_session_id",
            new=AsyncMock(return_value=messages),
        ),
        patch(
            "app.usecases.get_messages.GetMessagesUseCase.execute_count_by_session_id",
            new=AsyncMock(return_value=2),
        ),
    ):
        response = client.get(
            f"/sessions/{session_id}/messages/?page=1&size=10",
            headers=HEADERS,
        )

    assert response.status_code == 200
    items = response.json()["items"]
    assert items[0]["citations"] == [CITATION]
    assert items[1]["citations"] == []


def test_single_message_returns_citations(client):
    session_id = uuid4()
    message = _message(session_id, MessageType.ASSISTANT, [CITATION])
    with patch(
        "app.usecases.get_message.GetMessageUseCase.execute_by_id",
        new=AsyncMock(return_value=message),
    ):
        response = client.get(
            f"/sessions/{session_id}/messages/{message.id}/",
            headers=HEADERS,
        )

    assert response.status_code == 200
    assert response.json()["citations"] == [CITATION]


def test_legacy_citation_without_a_snippet_returns_null_snippet(client):
    session_id = uuid4()
    message = _message(session_id, MessageType.ASSISTANT, [LEGACY_CITATION])
    with patch(
        "app.usecases.get_message.GetMessageUseCase.execute_by_id",
        new=AsyncMock(return_value=message),
    ):
        response = client.get(
            f"/sessions/{session_id}/messages/{message.id}/",
            headers=HEADERS,
        )

    assert response.status_code == 200
    assert response.json()["citations"] == [
        {**LEGACY_CITATION, "snippet": None}
    ]
