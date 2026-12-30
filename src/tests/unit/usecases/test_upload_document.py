import logging
import os
from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4

import pytest

from app.domain.entities.document import DocumentRecord, DocumentStatus
from app.errors.errors import ExternalServiceError
from app.usecases import upload_document
from app.usecases.upload_document import UploadDocumentUseCase
from tests.fakes import InMemoryFileStorage

pytestmark = pytest.mark.asyncio


@pytest.fixture
def upload_dir(tmp_path):
    with patch.object(
        upload_document, "UPLOAD_DIR", str(tmp_path / "uploads")
    ):
        yield tmp_path / "uploads"


@pytest.fixture
def repo():
    repo = AsyncMock()
    repo.save.side_effect = lambda document: document
    return repo


def _files(upload_dir):
    return list(upload_dir.glob("*")) if upload_dir.exists() else []


async def test_original_is_saved_under_the_documents_key(upload_dir, repo):
    storage = InMemoryFileStorage()
    session_id = uuid4()

    result = await UploadDocumentUseCase(repo, storage).execute(
        b"%PDF original", "Report.pdf", session_id
    )

    key = f"documents/{session_id}/{result.document_id}.pdf"
    assert storage.files == {key: b"%PDF original"}
    assert storage.saved_content_types[key] == "application/pdf"


async def test_text_file_gets_a_text_content_type(upload_dir, repo):
    storage = InMemoryFileStorage()

    result = await UploadDocumentUseCase(repo, storage).execute(
        b"hello", "NOTES.TXT", uuid4()
    )

    (key,) = storage.files
    assert key.endswith(f"{result.document_id}.txt")
    assert storage.saved_content_types[key] == "text/plain; charset=utf-8"


async def test_working_copy_and_record_are_still_created(upload_dir, repo):
    storage = InMemoryFileStorage()

    result = await UploadDocumentUseCase(repo, storage).execute(
        b"data", "a.txt", uuid4()
    )

    assert os.path.exists(result.file_path)
    saved: DocumentRecord = repo.save.call_args.args[0]
    assert saved.status == DocumentStatus.PENDING
    assert result.status == "pending"


async def test_failed_storage_fails_the_upload_and_writes_nothing(
    upload_dir, repo
):
    storage = InMemoryFileStorage(fail_save=True)

    with pytest.raises(ExternalServiceError):
        await UploadDocumentUseCase(repo, storage).execute(
            b"data", "a.txt", uuid4()
        )

    repo.save.assert_not_called()
    assert _files(upload_dir) == []


async def test_failed_storage_does_not_leak_the_underlying_error(
    upload_dir, repo
):
    storage = InMemoryFileStorage(fail_save=True)

    with pytest.raises(ExternalServiceError) as raised:
        await UploadDocumentUseCase(repo, storage).execute(
            b"data", "a.txt", uuid4()
        )

    assert "secret detail" not in raised.value.detail
    assert raised.value.status_code == 502


async def test_failed_database_save_removes_original_and_working_copy(
    upload_dir, repo
):
    storage = InMemoryFileStorage()
    repo.save.side_effect = RuntimeError("database is down")

    with pytest.raises(RuntimeError, match="database is down"):
        await UploadDocumentUseCase(repo, storage).execute(
            b"data", "a.txt", uuid4()
        )

    assert storage.files == {}
    assert len(storage.deleted) == 1
    assert _files(upload_dir) == []


async def test_failed_cleanup_does_not_hide_the_original_error(
    upload_dir, repo
):
    storage = InMemoryFileStorage(fail_delete=True)
    repo.save.side_effect = RuntimeError("database is down")

    with pytest.raises(RuntimeError, match="database is down"):
        await UploadDocumentUseCase(repo, storage).execute(
            b"data", "a.txt", uuid4()
        )


async def test_failed_working_copy_removes_the_original(upload_dir, repo):
    storage = InMemoryFileStorage()

    with patch.object(
        upload_document.os, "makedirs", side_effect=OSError("disk")
    ):
        with pytest.raises(OSError):
            await UploadDocumentUseCase(repo, storage).execute(
                b"data", "a.txt", uuid4()
            )

    assert storage.files == {}
    repo.save.assert_not_called()


async def test_without_storage_the_upload_still_works_and_warns(
    upload_dir, repo, caplog
):
    with caplog.at_level(logging.WARNING):
        result = await UploadDocumentUseCase(repo).execute(
            b"data", "a.txt", uuid4()
        )

    assert os.path.exists(result.file_path)
    assert "not configured" in caplog.text
