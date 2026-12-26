import os
import sys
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

    from app.main import app
    from app.usecases.upload_document import UploadDocumentResponse

HEADERS = {"X-API-Key": "test-key"}
MB = 1024 * 1024


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def upload(client):
    """Upload helper with the use case and background task mocked."""
    document_id = uuid4()
    response = UploadDocumentResponse(
        document_id=document_id,
        file_path="uploads/secret-server-path.txt",
        status="pending",
    )
    with (
        patch(
            "app.usecases.upload_document.UploadDocumentUseCase.execute",
            new=AsyncMock(return_value=response),
        ) as execute,
        patch(
            "app.api.dependencies.rag_context.handlers.process_document_task"
        ),
    ):

        def _upload(name, content, content_type="application/octet-stream"):
            return client.post(
                f"/rag-context/documents/upload?session_id={uuid4()}",
                files={"file": (name, content, content_type)},
                headers=HEADERS,
            )

        _upload.execute = execute
        _upload.document_id = document_id
        yield _upload


def test_valid_txt_is_accepted_without_leaking_server_path(upload):
    response = upload("notes.txt", b"hello world")
    assert response.status_code == 201
    body = response.json()
    assert body == {
        "document_id": str(upload.document_id),
        "status": "pending",
    }


def test_valid_pdf_is_accepted(upload):
    assert upload("doc.pdf", b"%PDF-1.7 content").status_code == 201


def test_unsupported_extension_is_rejected(upload):
    assert upload("evil.exe", b"MZ").status_code == 400


def test_txt_over_limit_returns_413(upload):
    response = upload("big.txt", b"a" * (2 * MB + 1))
    assert response.status_code == 413
    upload.execute.assert_not_called()


def test_txt_at_limit_is_accepted(upload):
    assert upload("edge.txt", b"a" * (2 * MB)).status_code == 201


def test_pdf_allows_larger_files_than_txt(upload):
    assert upload("big.pdf", b"%PDF" + b"a" * (5 * MB)).status_code == 201


def test_pdf_over_limit_returns_413(upload):
    response = upload("huge.pdf", b"%PDF" + b"a" * (10 * MB))
    assert response.status_code == 413


def test_non_utf8_txt_is_rejected_at_upload(upload):
    response = upload("bad.txt", b"\xff\xfe\x00bad")
    assert response.status_code == 400
    upload.execute.assert_not_called()


def test_fake_pdf_is_rejected(upload):
    assert upload("fake.pdf", b"not really a pdf").status_code == 400


def test_empty_file_is_rejected(upload):
    assert upload("empty.txt", b"").status_code == 400


def test_over_long_file_name_is_rejected(upload):
    assert upload("a" * 300 + ".txt", b"hi").status_code == 400


def test_path_components_are_stripped_from_file_name(upload):
    response = upload("../../etc/passwd.txt", b"hi")
    assert response.status_code == 201
    assert upload.execute.call_args.kwargs["file_name"] == "passwd.txt"


def test_upload_requires_api_key(client):
    response = client.post(
        f"/rag-context/documents/upload?session_id={uuid4()}",
        files={"file": ("a.txt", b"hi")},
    )
    assert response.status_code == 401
