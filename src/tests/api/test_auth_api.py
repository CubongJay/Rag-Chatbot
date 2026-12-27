import os
import sys
from unittest.mock import Mock, patch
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

    from app.main import app


PROTECTED_ROUTES = [
    ("post", f"/rag-context/documents/upload?session_id={uuid4()}"),
    ("get", f"/rag-context/documents/status/{uuid4()}"),
    ("get", "/sessions/"),
    ("get", f"/sessions/{uuid4()}/messages/"),
]


@pytest.fixture
def client():
    return TestClient(app)


@pytest.mark.parametrize("method,path", PROTECTED_ROUTES)
def test_missing_api_key_is_rejected(client, method, path):
    response = getattr(client, method)(path)
    assert response.status_code == 401


@pytest.mark.parametrize("method,path", PROTECTED_ROUTES)
def test_wrong_api_key_is_rejected(client, method, path):
    response = getattr(client, method)(path, headers={"X-API-Key": "nope"})
    assert response.status_code == 401


def test_healthcheck_is_public(client):
    assert client.get("/healthcheck").status_code == 200
