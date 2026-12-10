"""Abstract persistence interface.

The business layer never talks to a file or a database directly. It talks to a
:class:`StorageBackend`, and any subclass can be plugged in:

* ``JsonFileStorage``  – a JSON file on disk (local development and demos)
* ``PostgresStorage``  – a PostgreSQL database (the deployed web application)
* ``MemoryStorage``    – an in-memory copy (automated tests)

This is **abstraction** and **polymorphism**: the Unit of Work calls ``read()``
and ``session()`` without knowing which concrete class it is talking to.

Data is exchanged as a *snapshot*: a plain dictionary with one list of records
per collection::

    {"schema_version": 1, "users": [...], "donations": [...], "requests": [...]}
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping
from contextlib import AbstractContextManager
from typing import Any, ClassVar

from foodbridge.domain.exceptions import StorageError

Snapshot = dict[str, Any]

SCHEMA_VERSION = 1
COLLECTIONS: tuple[str, ...] = ("users", "donations", "requests")


def empty_snapshot() -> Snapshot:
    return {"schema_version": SCHEMA_VERSION, "users": [], "donations": [], "requests": []}


def validate_snapshot(data: object) -> Snapshot:
    """Check the overall shape of loaded data before the mapper reads it."""
    if not isinstance(data, Mapping):
        raise StorageError("Stored data has an unexpected format (expected a JSON object).")
    version = data.get("schema_version", SCHEMA_VERSION)
    if version != SCHEMA_VERSION:
        raise StorageError(
            f"Stored data uses schema version {version}, but this version of FoodBridge "
            f"expects {SCHEMA_VERSION}."
        )
    snapshot = empty_snapshot()
    for collection in COLLECTIONS:
        records = data.get(collection, [])
        if not isinstance(records, list) or not all(isinstance(r, Mapping) for r in records):
            raise StorageError(f"Stored '{collection}' must be a list of records.")
        snapshot[collection] = [dict(record) for record in records]
    return snapshot


class StorageSession(ABC):
    """An exclusive read-modify-write session. Nothing else can write meanwhile."""

    @abstractmethod
    def load(self) -> Snapshot:
        """Read the latest committed data."""

    @abstractmethod
    def save(self, snapshot: Snapshot) -> None:
        """Replace the stored data with ``snapshot`` (committed when the session ends)."""


class StorageBackend(ABC):
    """Where FoodBridge keeps its data."""

    name: ClassVar[str] = "abstract"

    def initialize(self) -> None:  # noqa: B027 - optional hook, deliberately empty
        """Prepare the storage (create tables, folders...). Safe to call repeatedly."""

    @abstractmethod
    def read(self) -> Snapshot:
        """Return a consistent, read-only snapshot of all data."""

    @abstractmethod
    def session(self) -> AbstractContextManager[StorageSession]:
        """Open an exclusive session. Changes are kept only if the block finishes normally."""

    @abstractmethod
    def describe(self) -> str:
        """Human-readable location of the data (never includes passwords)."""

    def is_empty(self) -> bool:
        return not self.read()["users"]
