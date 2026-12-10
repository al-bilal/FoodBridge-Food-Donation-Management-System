"""Time abstraction.

Expiry rules depend on "today", so the domain never calls ``datetime.now()``
directly. Instead it receives a :class:`Clock`. Production code uses
:class:`SystemClock`; tests and the demo-data seeder use :class:`FixedClock`, which
can be moved forwards to replay a realistic history.

This is polymorphism through an abstract base class: any object that implements
``now()`` can be used wherever a ``Clock`` is expected.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import UTC, date, datetime, time, timedelta, tzinfo


def utc_now() -> datetime:
    """Current time as a timezone-aware UTC datetime."""
    return datetime.now(UTC)


def format_datetime(value: datetime) -> str:
    """Serialise an aware datetime as ISO-8601 in UTC (e.g. ``2026-12-11T09:30:00+00:00``)."""
    return value.astimezone(UTC).isoformat(timespec="seconds")


def parse_datetime(value: str) -> datetime:
    """Parse an ISO-8601 string; naive values are treated as UTC."""
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def parse_date(value: str) -> date:
    return date.fromisoformat(value)


class Clock(ABC):
    """Source of the current time for business rules."""

    def __init__(self, timezone: tzinfo = UTC) -> None:
        self._timezone = timezone

    @property
    def timezone(self) -> tzinfo:
        return self._timezone

    @abstractmethod
    def now(self) -> datetime:
        """Return the current moment as an aware UTC datetime."""

    def today(self) -> date:
        """The calendar date in the application's timezone."""
        return self.now().astimezone(self._timezone).date()

    def start_of_day(self, day: date) -> datetime:
        """Midnight at the start of ``day`` (application timezone), expressed in UTC."""
        return datetime.combine(day, time.min, tzinfo=self._timezone).astimezone(UTC)


class SystemClock(Clock):
    """The real wall clock."""

    def now(self) -> datetime:
        return utc_now()


class FixedClock(Clock):
    """A clock that only moves when told to (tests, seeding, demonstrations)."""

    def __init__(self, moment: datetime, timezone: tzinfo = UTC) -> None:
        super().__init__(timezone)
        self._moment = self._as_aware(moment)

    def now(self) -> datetime:
        return self._moment

    def set(self, moment: datetime) -> None:
        self._moment = self._as_aware(moment)

    def advance(self, *, days: float = 0, hours: float = 0, minutes: float = 0) -> None:
        self._moment += timedelta(days=days, hours=hours, minutes=minutes)

    @staticmethod
    def _as_aware(moment: datetime) -> datetime:
        return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)
