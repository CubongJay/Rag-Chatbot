from unittest.mock import AsyncMock, Mock, patch

import pytest

from app.infrastructure.storage import azure_blob_storage
from app.infrastructure.storage.azure_blob_storage import (
    CLIENT_OPTIONS,
    AzureBlobStorage,
    close_file_storage,
    get_file_storage,
)

pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
def fresh_cache():
    get_file_storage.cache_clear()
    yield
    get_file_storage.cache_clear()


def _storage():
    blob = Mock()
    blob.upload_blob = AsyncMock()
    blob.delete_blob = AsyncMock()
    service = Mock()
    service.get_blob_client = Mock(return_value=blob)
    service.close = AsyncMock()
    credential = Mock()
    credential.close = AsyncMock()
    return (
        AzureBlobStorage(service, "docs", credential),
        service,
        blob,
        credential,
    )


async def test_save_uploads_to_the_container_without_overwriting():
    storage, service, blob, _ = _storage()

    await storage.save("documents/s/d.pdf", b"bytes", "application/pdf")

    service.get_blob_client.assert_called_once_with(
        "docs", "documents/s/d.pdf"
    )
    args, kwargs = blob.upload_blob.call_args
    assert args == (b"bytes",)
    assert kwargs["overwrite"] is False
    assert kwargs["content_settings"].content_type == "application/pdf"


async def test_save_errors_are_not_swallowed():
    storage, _, blob, _ = _storage()
    blob.upload_blob.side_effect = RuntimeError("exists")

    with pytest.raises(RuntimeError):
        await storage.save("k", b"x", "text/plain")


async def test_delete_removes_the_blob():
    storage, service, blob, _ = _storage()

    await storage.delete("documents/s/d.pdf")

    service.get_blob_client.assert_called_once_with(
        "docs", "documents/s/d.pdf"
    )
    blob.delete_blob.assert_awaited_once()


async def test_close_closes_the_client_and_the_credential():
    storage, service, _, credential = _storage()

    await storage.close()

    service.close.assert_awaited_once()
    credential.close.assert_awaited_once()


def _settings(url, container):
    return Mock(
        azure_storage_account_url=url, azure_storage_container=container
    )


@pytest.mark.parametrize(
    "url,container",
    [(None, None), ("https://a.blob.core.windows.net/", None), (None, "docs")],
)
async def test_storage_is_off_unless_both_settings_are_present(url, container):
    with patch.object(
        azure_blob_storage,
        "get_settings",
        return_value=_settings(url, container),
    ):
        assert get_file_storage() is None


async def test_storage_is_built_from_the_settings_once():
    settings = _settings("https://a.blob.core.windows.net/", "docs")
    with (
        patch.object(
            azure_blob_storage, "get_settings", return_value=settings
        ),
        patch.object(azure_blob_storage, "BlobServiceClient") as client_cls,
        patch.object(
            azure_blob_storage, "DefaultAzureCredential"
        ) as credential_cls,
    ):
        first = get_file_storage()
        second = get_file_storage()

    assert first is second
    assert first.container == "docs"
    client_cls.assert_called_once_with(
        "https://a.blob.core.windows.net/",
        credential=credential_cls.return_value,
        **CLIENT_OPTIONS,
    )


async def test_closing_does_nothing_when_no_storage_was_created():
    with patch.object(azure_blob_storage, "get_settings") as get_settings:
        await close_file_storage()

    get_settings.assert_not_called()


async def test_closing_closes_a_created_storage():
    settings = _settings("https://a.blob.core.windows.net/", "docs")
    with (
        patch.object(
            azure_blob_storage, "get_settings", return_value=settings
        ),
        patch.object(azure_blob_storage, "BlobServiceClient") as client_cls,
        patch.object(
            azure_blob_storage, "DefaultAzureCredential"
        ) as credential_cls,
    ):
        client_cls.return_value.close = AsyncMock()
        credential_cls.return_value.close = AsyncMock()
        get_file_storage()
        await close_file_storage()

    client_cls.return_value.close.assert_awaited_once()
    credential_cls.return_value.close.assert_awaited_once()
