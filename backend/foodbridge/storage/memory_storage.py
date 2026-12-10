"""In-memory storage used by the automated tests.

The data is kept as a JSON *string*, not as live objects, so every load goes
through the same serialisation path as the real backends. Tests therefore catch
records that would not survive being saved and loaded again.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager

from foodbridge.storage.base import (
    Snapshot,
    StorageBackend,
    StorageSession,
    empty_snapshot,
    validate_snapshot,
)


class MemoryStorage(StorageBackend):
    name = "memory"

    def __init__(self, snapshot: Snapshot | None = None) -> None:
        self._lock = threading.RLock()
        self._text = json.dumps(validate_snapshot(snapshot or empty_snapshot()))
        self.saves = 0  # how many times data was committed (useful in tests)

    def read(self) -> Snapshot:
        with self._lock:
            return validate_snapshot(json.loads(self._text))

    @contextmanager
    def session(self) -> Iterator[StorageSession]:
        with self._lock:
            yield _MemorySession(self)

    def describe(self) -> str:
        return "in-memory storage"

    def _commit(self, snapshot: Snapshot) -> None:
        self._text = json.dumps(validate_snapshot(snapshot))
        self.saves += 1


class _MemorySession(StorageSession):
    def __init__(self, storage: MemoryStorage) -> None:
        self._storage = storage

    def load(self) -> Snapshot:
        return self._storage.read()

    def save(self, snapshot: Snapshot) -> None:
        self._storage._commit(snapshot)
