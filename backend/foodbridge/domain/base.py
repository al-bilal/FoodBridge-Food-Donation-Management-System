"""Base classes shared by every domain object.

* :class:`Entity` is the root of the inheritance tree. It gives each object an id
  and a creation time, and defines *value equality* (``==``) by id.
* :class:`TimelineMixin` adds an append-only activity history. FoodDonation and
  FoodRequest both need it, so they combine it with Entity through **multiple
  inheritance**::

      class FoodDonation(TimelineMixin, Entity): ...

  Both ``__init__`` methods accept ``**kwargs`` and pass what they do not use to
  ``super().__init__``, so each class in the method resolution order (MRO)
  initialises its own part exactly once.
"""

from __future__ import annotations

import bisect
import uuid
from abc import ABC, abstractmethod
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, ClassVar

from foodbridge.domain.clock import format_datetime, parse_datetime, utc_now


@dataclass(frozen=True, slots=True)
class TimelineEvent:
    """One immutable entry in an entity's history (a *value object*)."""

    at: datetime
    action: str
    message: str
    actor_id: str | None = None

    def to_record(self) -> dict[str, Any]:
        return {
            "at": format_datetime(self.at),
            "action": self.action,
            "message": self.message,
            "actor_id": self.actor_id,
        }

    @classmethod
    def from_record(cls, record: Mapping[str, Any]) -> TimelineEvent:
        return cls(
            at=parse_datetime(str(record["at"])),
            action=str(record["action"]),
            message=str(record["message"]),
            actor_id=record.get("actor_id"),
        )


class Entity(ABC):
    """Abstract root class: anything with an identity.

    Class variable ``ID_PREFIX`` is overridden by subclasses so ids are readable
    (``DON-1A2B3C4D`` for a donation, ``REQ-...`` for a request).
    """

    ID_PREFIX: ClassVar[str] = "ENT"

    def __init__(
        self,
        *,
        entity_id: str | None = None,
        created_at: datetime | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self._id = entity_id if entity_id is not None else self.generate_id()
        self._created_at = created_at if created_at is not None else utc_now()

    @classmethod
    def generate_id(cls) -> str:
        """Create a new id using the *calling class's* prefix (a class method)."""
        return f"{cls.ID_PREFIX}-{uuid.uuid4().hex[:8].upper()}"

    @property
    def id(self) -> str:
        return self._id

    @property
    def created_at(self) -> datetime:
        return self._created_at

    @abstractmethod
    def describe(self) -> str:
        """A one-line, human-readable description (implemented by every subclass)."""

    def __str__(self) -> str:
        return self.describe()

    def __repr__(self) -> str:
        return f"<{type(self).__name__} {self._id}>"

    def __eq__(self, other: object) -> bool:
        # Two objects are *equal* when they represent the same stored entity, even if
        # they are different objects in memory (e.g. loaded twice from storage).
        if not isinstance(other, Entity):
            return NotImplemented
        return type(self) is type(other) and self._id == other._id

    def __hash__(self) -> int:
        return hash((type(self).__name__, self._id))


class TimelineMixin:
    """Mixin that records what happened to an entity, in order."""

    def __init__(self, *, timeline: Iterable[TimelineEvent] = (), **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._timeline: list[TimelineEvent] = sorted(timeline, key=lambda event: event.at)

    @property
    def timeline(self) -> tuple[TimelineEvent, ...]:
        """Read-only view: a tuple cannot be modified by callers."""
        return tuple(self._timeline)

    def _record(
        self, at: datetime, action: str, message: str, actor_id: str | None = None
    ) -> TimelineEvent:
        event = TimelineEvent(at=at, action=action, message=message, actor_id=actor_id)
        # insort keeps the history chronological even if an event is recorded late
        # (e.g. an expiry that happened at midnight but is noticed at the next load).
        bisect.insort(self._timeline, event, key=lambda item: item.at)
        return event

    def _timeline_records(self) -> list[dict[str, Any]]:
        return [event.to_record() for event in self._timeline]
