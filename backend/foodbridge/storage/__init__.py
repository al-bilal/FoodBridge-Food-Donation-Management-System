"""Persistence adapters behind one abstract interface (see ``base.StorageBackend``)."""

from foodbridge.storage.base import (
    COLLECTIONS,
    SCHEMA_VERSION,
    Snapshot,
    StorageBackend,
    StorageSession,
    empty_snapshot,
)
from foodbridge.storage.factory import create_storage
from foodbridge.storage.json_storage import JsonFileStorage
from foodbridge.storage.mapper import SnapshotMapper
from foodbridge.storage.memory_storage import MemoryStorage

__all__ = [
    "COLLECTIONS",
    "SCHEMA_VERSION",
    "JsonFileStorage",
    "MemoryStorage",
    "Snapshot",
    "SnapshotMapper",
    "StorageBackend",
    "StorageSession",
    "create_storage",
    "empty_snapshot",
]
