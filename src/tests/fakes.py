from app.domain.interfaces.file_storage import FileStorage


class InMemoryFileStorage(FileStorage):
    """Stands in for blob storage in tests; can be told to fail."""

    def __init__(self, fail_save=False, fail_delete=False):
        self.fail_save = fail_save
        self.fail_delete = fail_delete
        self.files = {}
        self.saved_content_types = {}
        self.deleted = []

    async def save(self, key, content, content_type):
        if self.fail_save:
            raise RuntimeError("storage account says no (secret detail)")
        self.files[key] = content
        self.saved_content_types[key] = content_type

    async def delete(self, key):
        if self.fail_delete:
            raise RuntimeError("cannot delete")
        self.deleted.append(key)
        self.files.pop(key, None)
