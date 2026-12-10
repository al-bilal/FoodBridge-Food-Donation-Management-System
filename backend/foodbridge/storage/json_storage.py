"""JSON file storage for local development and classroom demonstrations.

Writes are *atomic*: the new content goes to a temporary file first and then
replaces the real file in one step (``os.replace``), so a crash can never leave a
half-written file behind. A re-entrant lock shared per file serialises sessions
inside the server process, so two simultaneous approvals cannot both succeed.

Not suitable for serverless hosting such as Vercel, whose filesystem is
temporary: there, :class:`~foodbridge.storage.postgres_storage.PostgresStorage`
is used instead (``Settings.validate`` refuses JSON storage on Vercel).
"""

from __future__ import annotations

import json
import os
import tempfile
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import ClassVar

from foodbridge.domain.exceptions import StorageError
from foodbridge.storage.base import (
    Snapshot,
    StorageBackend,
    StorageSession,
    empty_snapshot,
    validate_snapshot,
)


class JsonFileStorage(StorageBackend):
    """Keeps every collection in one human-readable JSON document."""

    name = "json"

    # One lock per file, shared by every instance in the process (a class variable).
    _locks: ClassVar[dict[Path, threading.RLock]] = {}
    _locks_guard: ClassVar[threading.Lock] = threading.Lock()

    def __init__(self, path: Path | str) -> None:
        self._path = Path(path).resolve()
        self._lock = self._lock_for(self._path)

    @classmethod
    def _lock_for(cls, path: Path) -> threading.RLock:
        with cls._locks_guard:
            return cls._locks.setdefault(path, threading.RLock())

    @property
    def path(self) -> Path:
        return self._path

    def initialize(self) -> None:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise StorageError(f"Cannot create the data folder {self._path.parent}: {exc}") from exc

    def read(self) -> Snapshot:
        with self._lock:
            return self._read_file()

    @contextmanager
    def session(self) -> Iterator[StorageSession]:
        with self._lock:
            yield _JsonSession(self)

    def describe(self) -> str:
        return f"JSON file at {self._path}"

    # -------------------------------------------------------------- file I/O --

    def _read_file(self) -> Snapshot:
        if not self._path.exists():
            return empty_snapshot()
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise StorageError(
                f"The data file {self._path.name} is not valid JSON (line {exc.lineno}). "
                "Restore it, or recreate the demo data with: python -m foodbridge seed --reset"
            ) from exc
        except OSError as exc:
            raise StorageError(f"Cannot read the data file {self._path}: {exc}") from exc
        return validate_snapshot(data)

    def _write_file(self, snapshot: Snapshot) -> None:
        self.initialize()
        text = json.dumps(snapshot, indent=2, ensure_ascii=False)
        handle, temp_name = tempfile.mkstemp(
            prefix=f".{self._path.name}.", suffix=".tmp", dir=self._path.parent
        )
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                stream.write(text)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp_name, self._path)
        except OSError as exc:
            Path(temp_name).unlink(missing_ok=True)
            raise StorageError(f"Cannot write the data file {self._path}: {exc}") from exc


class _JsonSession(StorageSession):
    def __init__(self, storage: JsonFileStorage) -> None:
        self._storage = storage

    def load(self) -> Snapshot:
        return self._storage._read_file()

    def save(self, snapshot: Snapshot) -> None:
        self._storage._write_file(validate_snapshot(snapshot))
