"""Choose the storage backend named in the settings (a simple factory function)."""

from __future__ import annotations

from foodbridge.config import Settings
from foodbridge.domain.exceptions import ConfigurationError
from foodbridge.storage.base import StorageBackend
from foodbridge.storage.json_storage import JsonFileStorage
from foodbridge.storage.memory_storage import MemoryStorage


def create_storage(settings: Settings) -> StorageBackend:
    if settings.storage_backend == "json":
        return JsonFileStorage(settings.data_file)
    if settings.storage_backend == "memory":
        return MemoryStorage()
    if settings.storage_backend == "postgres":
        # Imported here so the database driver is only loaded when it is actually used.
        from foodbridge.storage.postgres_storage import PostgresStorage

        return PostgresStorage(settings.database_url)
    raise ConfigurationError(f"Unknown storage backend {settings.storage_backend!r}.")
