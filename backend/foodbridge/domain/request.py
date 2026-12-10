"""The FoodRequest class: a charity asking for part of a donation.

Allowed status transitions (a class-level constant, ``TRANSITIONS``)::

    PENDING ──approve──▶ APPROVED ──complete──▶ COMPLETED
       │
       └────reject────▶ REJECTED

Anything else -- approving twice, completing a pending request, approving a
rejected one -- raises :class:`InvalidStatusTransitionError`. Because the check
runs inside the domain object, it protects every caller (API, CLI, tests).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from types import MappingProxyType
from typing import Any, ClassVar

from foodbridge.domain.base import Entity, TimelineEvent, TimelineMixin
from foodbridge.domain.clock import format_datetime, parse_datetime
from foodbridge.domain.donation import FoodDonation
from foodbridge.domain.enums import FoodCategory, FoodUnit, Permission, RequestStatus
from foodbridge.domain.exceptions import (
    InvalidStatusTransitionError,
    NotFoundError,
    PermissionDeniedError,
)
from foodbridge.domain.users import Charity, User
from foodbridge.domain.validation import clean_multiline, clean_text, coerce_enum


@dataclass(frozen=True, slots=True)
class DonationSnapshot:
    """What the charity asked for, frozen at request time.

    Like an order line that keeps the product name and price from the moment of
    purchase, the snapshot keeps a request readable in history even if the donor
    later deletes the (never-allocated) donation.
    """

    donation_id: str
    food_name: str
    category: FoodCategory
    unit: FoodUnit
    donor_id: str
    donor_name: str

    @classmethod
    def of(cls, donation: FoodDonation) -> DonationSnapshot:
        return cls(
            donation_id=donation.id,
            food_name=donation.food_name,
            category=donation.category,
            unit=donation.unit,
            donor_id=donation.donor_id,
            donor_name=donation.donor.name,
        )

    def to_record(self) -> dict[str, str]:
        return {
            "donation_id": self.donation_id,
            "food_name": self.food_name,
            "category": self.category.value,
            "unit": self.unit.value,
            "donor_id": self.donor_id,
            "donor_name": self.donor_name,
        }

    @classmethod
    def from_record(cls, record: Mapping[str, Any]) -> DonationSnapshot:
        return cls(
            donation_id=str(record["donation_id"]),
            food_name=str(record["food_name"]),
            category=FoodCategory.from_value(record["category"]),
            unit=FoodUnit.from_value(record["unit"]),
            donor_id=str(record["donor_id"]),
            donor_name=str(record["donor_name"]),
        )


class FoodRequest(TimelineMixin, Entity):
    """A charity's request for a quantity of one donation."""

    ID_PREFIX = "REQ"
    NOTE_MAX_LENGTH: ClassVar[int] = 300
    REASON_MIN_LENGTH: ClassVar[int] = 3
    REASON_MAX_LENGTH: ClassVar[int] = 300

    TRANSITIONS: ClassVar[Mapping[RequestStatus, frozenset[RequestStatus]]] = MappingProxyType(
        {
            RequestStatus.PENDING: frozenset({RequestStatus.APPROVED, RequestStatus.REJECTED}),
            RequestStatus.APPROVED: frozenset({RequestStatus.COMPLETED}),
            RequestStatus.REJECTED: frozenset(),
            RequestStatus.COMPLETED: frozenset(),
        }
    )
    _VERBS: ClassVar[Mapping[RequestStatus, str]] = MappingProxyType(
        {
            RequestStatus.APPROVED: "approved",
            RequestStatus.REJECTED: "rejected",
            RequestStatus.COMPLETED: "marked as completed",
        }
    )

    def __init__(
        self,
        donation: FoodDonation | None,
        charity: Charity,
        quantity: int,
        *,
        note: str = "",
        status: RequestStatus | str = RequestStatus.PENDING,
        snapshot: DonationSnapshot | None = None,
        decided_at: datetime | None = None,
        decided_by_id: str | None = None,
        decision_note: str = "",
        completed_at: datetime | None = None,
        completed_by_id: str | None = None,
        entity_id: str | None = None,
        created_at: datetime | None = None,
        timeline: Iterable[TimelineEvent] = (),
    ) -> None:
        super().__init__(entity_id=entity_id, created_at=created_at, timeline=timeline)
        if not isinstance(charity, Charity):
            raise PermissionDeniedError("Only charity accounts can request food.")
        if snapshot is None:
            if donation is None:
                raise ValueError("A request needs its donation or a snapshot of it.")
            snapshot = DonationSnapshot.of(donation)
        self._charity = charity
        self._quantity = FoodDonation.validate_quantity(quantity)
        self._note = clean_multiline(
            note, field="note", label="Note", max_length=self.NOTE_MAX_LENGTH
        )
        self._status = coerce_enum(RequestStatus, status, field="status", label="request status")
        self._snapshot = snapshot
        self._decided_at = decided_at
        self._decided_by_id = decided_by_id
        self._decision_note = decision_note
        self._completed_at = completed_at
        self._completed_by_id = completed_by_id
        self._donation: FoodDonation | None = donation
        if donation is not None:
            donation.attach_request(self)  # last: only a fully valid request is attached

    # ------------------------------------------------------------ properties --

    @property
    def donation(self) -> FoodDonation | None:
        """The live donation, or ``None`` if the donor deleted it after a rejection."""
        return self._donation

    @property
    def donation_id(self) -> str:
        return self._snapshot.donation_id

    @property
    def snapshot(self) -> DonationSnapshot:
        return self._snapshot

    @property
    def charity(self) -> Charity:
        return self._charity

    @property
    def charity_id(self) -> str:
        return self._charity.id

    @property
    def quantity(self) -> int:
        return self._quantity

    @property
    def note(self) -> str:
        return self._note

    @property
    def status(self) -> RequestStatus:
        return self._status

    @property
    def food_name(self) -> str:
        return self._snapshot.food_name

    @property
    def category(self) -> FoodCategory:
        return self._snapshot.category

    @property
    def unit(self) -> FoodUnit:
        return self._snapshot.unit

    @property
    def decided_at(self) -> datetime | None:
        return self._decided_at

    @property
    def decided_by_id(self) -> str | None:
        return self._decided_by_id

    @property
    def decision_note(self) -> str:
        return self._decision_note

    @property
    def completed_at(self) -> datetime | None:
        return self._completed_at

    @property
    def completed_by_id(self) -> str | None:
        return self._completed_by_id

    @property
    def closed_automatically(self) -> bool:
        """Rejected by the system (expiry or stock) rather than by an administrator."""
        return self._status is RequestStatus.REJECTED and self._decided_by_id is None

    def format_quantity(self) -> str:
        return self._snapshot.unit.format_amount(self._quantity)

    # ------------------------------------------------------------ workflow --

    def record_submission(self) -> None:
        self._record(
            self.created_at,
            "submitted",
            f"{self._charity.name} requested {self.format_quantity()} of {self.food_name}.",
            self.charity_id,
        )

    def approve(self, reviewer: User, *, at: datetime, today: date) -> list[FoodRequest]:
        """Reserve the food. Returns other pending requests closed as a consequence."""
        reviewer.require(Permission.REVIEW_REQUESTS, "approve requests")
        self._ensure_transition(RequestStatus.APPROVED)
        donation = self._require_donation()
        donation.ensure_can_allocate(self._quantity, today)  # re-checked at approval time
        self._status = RequestStatus.APPROVED
        self._decided_at = at
        self._decided_by_id = reviewer.id
        self._record(
            at,
            "approved",
            f"Approved by {reviewer.name}: {self.format_quantity()} reserved for "
            f"{self._charity.name}.",
            reviewer.id,
        )
        donation.log_request_activity(
            at,
            "request_approved",
            f"Approved {self._charity.name}'s request for {self.format_quantity()} ({self.id}).",
            reviewer.id,
        )
        return donation.refresh_status(at, today, reviewer.id)

    def reject(self, reviewer: User, *, reason: str, at: datetime) -> None:
        """Decline the request. Stock is untouched because pending requests hold none."""
        reviewer.require(Permission.REVIEW_REQUESTS, "reject requests")
        self._ensure_transition(RequestStatus.REJECTED)
        note = clean_text(
            reason,
            field="reason",
            label="Reason",
            min_length=self.REASON_MIN_LENGTH,
            max_length=self.REASON_MAX_LENGTH,
        )
        self._status = RequestStatus.REJECTED
        self._decided_at = at
        self._decided_by_id = reviewer.id
        self._decision_note = note
        self._record(at, "rejected", f"Rejected by {reviewer.name}: {note}", reviewer.id)
        if self._donation is not None:
            self._donation.log_request_activity(
                at,
                "request_rejected",
                f"Rejected {self._charity.name}'s request for {self.format_quantity()} "
                f"({self.id}).",
                reviewer.id,
            )

    def complete(self, reviewer: User, *, at: datetime, today: date) -> None:
        """Confirm that the reserved food was handed over to the charity."""
        reviewer.require(Permission.REVIEW_REQUESTS, "complete requests")
        self._ensure_transition(RequestStatus.COMPLETED)
        donation = self._require_donation()
        self._status = RequestStatus.COMPLETED
        self._completed_at = at
        self._completed_by_id = reviewer.id
        self._record(
            at,
            "completed",
            f"Handover confirmed by {reviewer.name}: {self.format_quantity()} delivered to "
            f"{self._charity.name}.",
            reviewer.id,
        )
        donation.log_request_activity(
            at,
            "request_completed",
            f"{self.format_quantity()} handed over to {self._charity.name} ({self.id}).",
            reviewer.id,
        )
        donation.refresh_status(at, today, reviewer.id)

    def close_automatically(self, reason: str, at: datetime) -> None:
        """System rejection of a pending request that can no longer be fulfilled."""
        if self._status is not RequestStatus.PENDING:
            return
        self._status = RequestStatus.REJECTED
        self._decided_at = at
        self._decided_by_id = None
        self._decision_note = reason
        self._record(at, "auto_rejected", reason)

    def detach_donation(self) -> None:
        """Forget the live donation (only ever happens to rejected requests)."""
        if self._status is not RequestStatus.REJECTED:
            raise InvalidStatusTransitionError("Only rejected requests can outlive their donation.")
        self._donation = None

    # ------------------------------------------------------------- helpers --

    def _ensure_transition(self, target: RequestStatus) -> None:
        if target in self.TRANSITIONS[self._status]:
            return
        verb = self._VERBS[target]
        if target is self._status:
            raise InvalidStatusTransitionError(f"This request has already been {verb}.")
        sources = [
            source.label.lower()
            for source, targets in self.TRANSITIONS.items()
            if target in targets
        ]
        raise InvalidStatusTransitionError(
            f"Only {' or '.join(sources)} requests can be {verb}; "
            f"this request is {self._status.label.lower()}."
        )

    def _require_donation(self) -> FoodDonation:
        if self._donation is None:
            raise NotFoundError("The donation for this request no longer exists.")
        return self._donation

    # --------------------------------------------------------- persistence --

    def describe(self) -> str:
        return f"{self._charity.name} requests {self.format_quantity()} of {self.food_name}"

    def to_record(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "donation_id": self.donation_id,
            "charity_id": self.charity_id,
            "quantity": self._quantity,
            "note": self._note,
            "status": self._status.value,
            "snapshot": self._snapshot.to_record(),
            "decided_at": format_datetime(self._decided_at) if self._decided_at else None,
            "decided_by_id": self._decided_by_id,
            "decision_note": self._decision_note,
            "completed_at": format_datetime(self._completed_at) if self._completed_at else None,
            "completed_by_id": self._completed_by_id,
            "created_at": format_datetime(self.created_at),
            "timeline": self._timeline_records(),
        }

    @classmethod
    def from_record(
        cls, record: Mapping[str, Any], *, donation: FoodDonation | None, charity: Charity
    ) -> FoodRequest:
        decided_at = record.get("decided_at")
        completed_at = record.get("completed_at")
        return cls(
            donation,
            charity,
            int(record["quantity"]),
            note=record.get("note", ""),
            status=record["status"],
            snapshot=DonationSnapshot.from_record(record["snapshot"]),
            decided_at=parse_datetime(str(decided_at)) if decided_at else None,
            decided_by_id=record.get("decided_by_id"),
            decision_note=record.get("decision_note", ""),
            completed_at=parse_datetime(str(completed_at)) if completed_at else None,
            completed_by_id=record.get("completed_by_id"),
            entity_id=record["id"],
            created_at=parse_datetime(str(record["created_at"])),
            timeline=[TimelineEvent.from_record(item) for item in record.get("timeline", [])],
        )
