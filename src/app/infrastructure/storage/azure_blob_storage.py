import logging
from functools import lru_cache
from typing import Optional

from azure.identity.aio import DefaultAzureCredential
from azure.storage.blob import ContentSettings
from azure.storage.blob.aio import BlobServiceClient

from app.config.settings import get_settings
from app.domain.interfaces.file_storage import FileStorage

logger = logging.getLogger(__name__)


CLIENT_OPTIONS = {
    "retry_total": 2,
    "initial_backoff": 1,
    "increment_base": 2,
    "connection_timeout": 10,
}


class AzureBlobStorage(FileStorage):
    """Keeps files in an Azure Blob Storage container."""

    def __init__(
        self,
        service_client: BlobServiceClient,
        container: str,
        credential: Optional[DefaultAzureCredential] = None,
    ):
        self.service_client = service_client
        self.container = container
        self.credential = credential

    async def save(self, key: str, content: bytes, content_type: str) -> None:
        blob = self.service_client.get_blob_client(self.container, key)
        await blob.upload_blob(
            content,
            overwrite=False,
            content_settings=ContentSettings(content_type=content_type),
        )

    async def delete(self, key: str) -> None:
        blob = self.service_client.get_blob_client(self.container, key)
        await blob.delete_blob()

    async def close(self) -> None:
        await self.service_client.close()
        if self.credential is not None:
            await self.credential.close()


@lru_cache
def get_file_storage() -> Optional[AzureBlobStorage]:
    """The process-wide storage, or None when it is not configured."""
    settings = get_settings()
    if not (
        settings.azure_storage_account_url and settings.azure_storage_container
    ):
        return None
    credential = DefaultAzureCredential()
    client = BlobServiceClient(
        settings.azure_storage_account_url,
        credential=credential,
        **CLIENT_OPTIONS,
    )
    return AzureBlobStorage(
        client, settings.azure_storage_container, credential
    )


async def close_file_storage() -> None:
    """Close the cached storage client, if one was created."""
    if get_file_storage.cache_info().currsize == 0:
        return
    storage = get_file_storage()
    if storage is not None:
        await storage.close()
