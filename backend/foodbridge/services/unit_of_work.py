"""Unit of Work: one business transaction.

``write()`` opens an exclusive storage session, rebuilds the object graph,
applies time-based rules, lets the caller change objects, and saves the result
only if the block finishes without an exception. If a business rule raises
(say, ``InsufficientQuantityError``), nothing is saved -- the operation is atomic.

``read()`` does the same without saving, for pages that only display data.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from foodbridge.domain.clock import Clock
from foodbridge.domain.manager import DonationManager
from foodbridge.storage.base import StorageBackend
from foodbridge.storage.mapper import SnapshotMapper


class UnitOfWork:
    def __init__(
        self, storage: StorageBackend, clock: Clock, mapper: SnapshotMapper | None = None
    ) -> None:
        self._storage = storage
        self._clock = clock
        self._mapper = mapper if mapper is not None else SnapshotMapper()

    @property
    def storage(self) -> StorageBackend:
        return self._storage

    @property
    def clock(self) -> Clock:
        return self._clock

    @contextmanager
    def read(self) -> Iterator[DonationManager]:
        manager = self._mapper.to_manager(self._storage.read(), self._clock)
        manager.synchronize()  # expiry is applied in memory; the next write persists it
        yield manager

    @contextmanager
    def write(self) -> Iterator[DonationManager]:
        with self._storage.session() as session:
            manager = self._mapper.to_manager(session.load(), self._clock)
            manager.synchronize()
            yield manager
            session.save(self._mapper.to_snapshot(manager))
