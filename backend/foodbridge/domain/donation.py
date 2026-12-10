"""The FoodDonation class: a batch of surplus food offered by a donor.

Design decisions worth noticing
--------------------------------
* **Derived quantities.** The donation keeps references to its requests and
  *computes* how much is allocated and delivered::

      available = quantity − (approved + completed request quantities)

  Nothing is stored twice, so the numbers can never get out of sync. Rejected and
  pending requests do not consume stock; approval is the moment food is reserved.

* **Derived status.** The status follows from the quantities and the dates:

  ===================  ==================================================
  Available            nothing allocated yet and not expired
  Partially Requested  some, but not all, of the quantity is allocated
  Fully Requested      everything is allocated; handovers still running
  Completed            everything was allocated *and* handed over
  Expired              expired (date passed or marked) with food left over
  ===================  ==================================================

* **Composition / aggregation.** A donation *has a* ``FoodItem`` (value object)
  and *refers to* its ``Donor`` and its ``FoodRequest`` objects.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any, ClassVar

from foodbridge.domain.base import Entity, TimelineEvent, TimelineMixin
from foodbridge.domain.clock import format_datetime, parse_date, parse_datetime
from foodbridge.domain.enums import DonationStatus, FoodCategory, FoodUnit, RequestStatus
from foodbridge.domain.exceptions import (
    DonationExpiredError,
    DonationLockedError,
    InsufficientQuantityError,
    InvalidStatusTransitionError,
    PermissionDeniedError,
    ValidationError,
)
from foodbridge.domain.users import Donor
from foodbridge.domain.validation import clean_multiline, clean_text, coerce_enum
from foodbridge.domain.values import FoodItem

if TYPE_CHECKING:
    from foodbridge.domain.request import FoodRequest


class FoodDonation(TimelineMixin, Entity):
    """Surplus food listed by a donor and shared out to charities through requests."""

    ID_PREFIX = "DON"
    MIN_QUANTITY: ClassVar[int] = 1
    MAX_QUANTITY: ClassVar[int] = 10_000
    MAX_DAYS_AHEAD: ClassVar[int] = 30
    MAX_SHELF_LIFE_DAYS: ClassVar[int] = 365
    DESCRIPTION_MAX_LENGTH: ClassVar[int] = 500
    PICKUP_MAX_LENGTH: ClassVar[int] = 160
    REASON_MIN_LENGTH: ClassVar[int] = 3
    REASON_MAX_LENGTH: ClassVar[int] = 200

    def __init__(
        self,
        donor: Donor,
        food: FoodItem,
        quantity: int,
        donation_date: date,
        expiry_date: date,
        *,
        description: str = "",
        pickup_address: str = "",
        status: DonationStatus | str = DonationStatus.AVAILABLE,
        expired_manually: bool = False,
        expiry_note: str = "",
        updated_at: datetime | None = None,
        entity_id: str | None = None,
        created_at: datetime | None = None,
        timeline: Iterable[TimelineEvent] = (),
    ) -> None:
        super().__init__(entity_id=entity_id, created_at=created_at, timeline=timeline)
        if not isinstance(donor, Donor):
            raise PermissionDeniedError("Only donor accounts can list donations.")
        if not isinstance(food, FoodItem):
            raise TypeError("food must be a FoodItem instance")
        self.validate_dates(donation_date, expiry_date)
        self._donor = donor
        self._food = food
        self._quantity = self.validate_quantity(quantity)
        self._donation_date = donation_date
        self._expiry_date = expiry_date
        self._description = self._clean_description(description)
        self._pickup_address = self._clean_pickup(pickup_address)
        self._status = coerce_enum(DonationStatus, status, field="status", label="donation status")
        self._expired_manually = bool(expired_manually)
        self._expiry_note = expiry_note
        self._updated_at = updated_at if updated_at is not None else self.created_at
        self._requests: list[FoodRequest] = []

    # ------------------------------------------------------- static helpers --

    @staticmethod
    def validate_quantity(value: object, field: str = "quantity") -> int:
        """Quantities are whole numbers between 1 and ``MAX_QUANTITY``."""
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValidationError("Quantity must be a whole number.", field=field)
        if value < FoodDonation.MIN_QUANTITY:
            raise ValidationError("Quantity must be at least 1.", field=field)
        if value > FoodDonation.MAX_QUANTITY:
            raise ValidationError(
                f"Quantity cannot be more than {FoodDonation.MAX_QUANTITY:,}.", field=field
            )
        return value

    @staticmethod
    def validate_dates(donation_date: date, expiry_date: date) -> None:
        """Rules that always hold, whenever the donation was created."""
        if not isinstance(donation_date, date):
            raise ValidationError("Donation date is required.", field="donation_date")
        if not isinstance(expiry_date, date):
            raise ValidationError("Expiry date is required.", field="expiry_date")
        if expiry_date < donation_date:
            raise ValidationError(
                "The expiry date cannot be earlier than the donation date.", field="expiry_date"
            )
        if (expiry_date - donation_date).days > FoodDonation.MAX_SHELF_LIFE_DAYS:
            raise ValidationError(
                f"The expiry date must be within {FoodDonation.MAX_SHELF_LIFE_DAYS} days "
                "of the donation date.",
                field="expiry_date",
            )

    @classmethod
    def check_listing_dates(
        cls,
        today: date,
        donation_date: date | None = None,
        expiry_date: date | None = None,
    ) -> None:
        """Rules that apply when a date is *chosen* (on creation or when it is edited)."""
        if donation_date is not None:
            if donation_date < today:
                raise ValidationError(
                    "The donation date cannot be in the past.", field="donation_date"
                )
            if donation_date > today + timedelta(days=cls.MAX_DAYS_AHEAD):
                raise ValidationError(
                    f"The donation date must be within the next {cls.MAX_DAYS_AHEAD} days.",
                    field="donation_date",
                )
        if expiry_date is not None and expiry_date < today:
            raise ValidationError(
                "This food would already be expired. Choose an expiry date from today onwards.",
                field="expiry_date",
            )

    @classmethod
    def _clean_description(cls, value: object) -> str:
        return clean_multiline(
            value, field="description", label="Description", max_length=cls.DESCRIPTION_MAX_LENGTH
        )

    @classmethod
    def _clean_pickup(cls, value: object) -> str:
        return clean_text(
            value, field="pickup_address", label="Pickup address", max_length=cls.PICKUP_MAX_LENGTH
        )

    # ------------------------------------------------------------ properties --

    @property
    def donor(self) -> Donor:
        return self._donor

    @property
    def donor_id(self) -> str:
        return self._donor.id

    @property
    def food(self) -> FoodItem:
        return self._food

    @property
    def food_name(self) -> str:
        return self._food.name

    @property
    def category(self) -> FoodCategory:
        return self._food.category

    @property
    def unit(self) -> FoodUnit:
        return self._food.unit

    @property
    def quantity(self) -> int:
        """The total amount originally donated."""
        return self._quantity

    @property
    def donation_date(self) -> date:
        return self._donation_date

    @property
    def expiry_date(self) -> date:
        return self._expiry_date

    @property
    def description(self) -> str:
        return self._description

    @property
    def pickup_address(self) -> str:
        return self._pickup_address

    @property
    def status(self) -> DonationStatus:
        return self._status

    @property
    def expired_manually(self) -> bool:
        return self._expired_manually

    @property
    def expiry_note(self) -> str:
        return self._expiry_note

    @property
    def updated_at(self) -> datetime:
        return self._updated_at

    @property
    def requests(self) -> tuple[FoodRequest, ...]:
        return tuple(self._requests)

    @property
    def pending_requests(self) -> list[FoodRequest]:
        return [r for r in self._requests if r.status is RequestStatus.PENDING]

    # ---------------------------------------------------- derived quantities --

    @property
    def allocated_quantity(self) -> int:
        """Reserved for approved requests plus already handed over."""
        return sum(r.quantity for r in self._requests if r.status.holds_stock)

    @property
    def delivered_quantity(self) -> int:
        return sum(r.quantity for r in self._requests if r.status is RequestStatus.COMPLETED)

    @property
    def pending_quantity(self) -> int:
        return sum(r.quantity for r in self.pending_requests)

    @property
    def available_quantity(self) -> int:
        return self._quantity - self.allocated_quantity

    def format_quantity(self, amount: int | None = None) -> str:
        return self._food.format_quantity(self._quantity if amount is None else amount)

    # ------------------------------------------------------- dates & status --

    def is_past_expiry(self, today: date) -> bool:
        """Food is usable through its expiry date and expires the day after."""
        return today > self._expiry_date

    def is_expired(self, today: date) -> bool:
        return self._expired_manually or self.is_past_expiry(today)

    def days_until_expiry(self, today: date) -> int:
        return (self._expiry_date - today).days

    def compute_status(self, today: date) -> DonationStatus:
        if self.available_quantity <= 0:
            if self.delivered_quantity == self._quantity:
                return DonationStatus.COMPLETED
            return DonationStatus.FULLY_REQUESTED
        if self.is_expired(today):
            return DonationStatus.EXPIRED
        if self.allocated_quantity > 0:
            return DonationStatus.PARTIALLY_REQUESTED
        return DonationStatus.AVAILABLE

    def accepts_requests(self, today: date) -> bool:
        return self.compute_status(today).is_open and self.available_quantity > 0

    def refresh_status(
        self, at: datetime, today: date, actor_id: str | None = None
    ) -> list[FoodRequest]:
        """Re-derive the status and close requests that can no longer be fulfilled.

        Returns the pending requests that were closed automatically.
        """
        new_status = self.compute_status(today)
        if new_status is not self._status:
            previous, self._status = self._status, new_status
            self._record(
                at,
                "status_changed",
                f"Status changed from {previous.label} to {new_status.label}.",
                actor_id,
            )
        return self._close_unfulfillable_requests(at, today)

    def _close_unfulfillable_requests(self, at: datetime, today: date) -> list[FoodRequest]:
        """Available stock never grows back, so these requests could never be approved."""
        closed: list[FoodRequest] = []
        expired = self.is_expired(today)
        available = self.available_quantity
        for request in self.pending_requests:
            if expired and available > 0:
                reason = (
                    "the donation was marked as no longer available"
                    if self._expired_manually
                    else "the donation expired before this request was approved"
                )
            elif request.quantity > available:
                reason = (
                    "the donation was fully allocated to other requests"
                    if available == 0
                    else f"only {self.format_quantity(available)} remained after other approvals"
                )
            else:
                continue
            request.close_automatically(f"Closed automatically: {reason}.", at)
            self._record(
                at,
                "request_closed",
                f"Closed {request.charity.name}'s pending request ({request.id}): {reason}.",
            )
            closed.append(request)
        return closed

    # ------------------------------------------------------------- rules ----

    @property
    def has_active_requests(self) -> bool:
        """Pending, approved or completed requests lock the donation's details."""
        return any(r.status.is_active for r in self._requests)

    def can_edit(self, today: date) -> bool:
        return not self.has_active_requests and not self.is_expired(today)

    def can_delete(self) -> bool:
        return not self.has_active_requests

    def can_mark_expired(self, today: date) -> bool:
        return not self.is_expired(today) and self.available_quantity > 0

    def ensure_editable(self, today: date) -> None:
        if self.has_active_requests:
            raise DonationLockedError(
                "This donation can no longer be edited because a charity has already requested it."
            )
        if self.is_expired(today):
            raise DonationLockedError("Expired donations cannot be edited.")

    def ensure_deletable(self) -> None:
        if self.has_active_requests:
            raise DonationLockedError(
                "This donation cannot be deleted because it has pending, approved or "
                "completed requests. Mark it as expired instead if the food is no longer available."
            )

    def ensure_accepts_request(self, quantity: int, today: date) -> None:
        """Checks made when a charity submits a request."""
        if self.is_expired(today):
            raise DonationExpiredError("This donation has expired and can no longer be requested.")
        available = self.available_quantity
        if available <= 0:
            raise InsufficientQuantityError("This donation has already been fully allocated.")
        if quantity > available:
            raise InsufficientQuantityError(
                f"You can request at most {self.format_quantity(available)}; "
                "that is all that is still available.",
                field="quantity",
            )

    def ensure_can_allocate(self, quantity: int, today: date) -> None:
        """Checks repeated at approval time, because stock may have changed since."""
        if self.is_expired(today):
            raise DonationExpiredError(
                "This donation has expired, so the request cannot be approved."
            )
        if quantity > self.available_quantity:
            raise InsufficientQuantityError(
                f"Only {self.format_quantity(self.available_quantity)} remain available, "
                f"so a request for {self.format_quantity(quantity)} cannot be approved."
            )

    # ------------------------------------------------------- state changes ---

    def record_listing(self) -> None:
        self._record(
            self.created_at,
            "created",
            f"Listed {self.format_quantity()} of {self.food_name}.",
            self.donor_id,
        )

    def update_details(
        self,
        *,
        at: datetime,
        today: date,
        actor_id: str,
        food: FoodItem | None = None,
        quantity: int | None = None,
        donation_date: date | None = None,
        expiry_date: date | None = None,
        description: str | None = None,
        pickup_address: str | None = None,
    ) -> list[str]:
        """Edit the listing (only while no charity depends on it).

        Arguments left as ``None`` keep their current value. All new values are
        validated before any of them is applied. Returns the changed field names.
        """
        self.ensure_editable(today)
        new_food = food if food is not None else self._food
        new_quantity = self.validate_quantity(quantity) if quantity is not None else self._quantity
        new_donation_date = donation_date if donation_date is not None else self._donation_date
        new_expiry_date = expiry_date if expiry_date is not None else self._expiry_date
        new_description = (
            self._clean_description(description) if description is not None else self._description
        )
        new_pickup = (
            self._clean_pickup(pickup_address)
            if pickup_address is not None
            else self._pickup_address
        )

        self.validate_dates(new_donation_date, new_expiry_date)
        self.check_listing_dates(
            today,
            donation_date=new_donation_date if new_donation_date != self._donation_date else None,
            expiry_date=new_expiry_date if new_expiry_date != self._expiry_date else None,
        )

        changes: Mapping[str, tuple[object, object]] = {
            "food name": (self._food.name, new_food.name),
            "category": (self._food.category, new_food.category),
            "unit": (self._food.unit, new_food.unit),
            "quantity": (self._quantity, new_quantity),
            "donation date": (self._donation_date, new_donation_date),
            "expiry date": (self._expiry_date, new_expiry_date),
            "description": (self._description, new_description),
            "pickup address": (self._pickup_address, new_pickup),
        }
        changed = [name for name, (before, after) in changes.items() if before != after]
        if not changed:
            return []

        self._food = new_food
        self._quantity = new_quantity
        self._donation_date = new_donation_date
        self._expiry_date = new_expiry_date
        self._description = new_description
        self._pickup_address = new_pickup
        self._record(at, "updated", f"Updated {', '.join(changed)}.", actor_id)
        self.refresh_status(at, today, actor_id)
        return changed

    def mark_expired(
        self, *, at: datetime, today: date, actor_id: str, reason: str
    ) -> list[FoodRequest]:
        """Take the unallocated food off the platform (spoiled, already used, invalid...).

        Approved requests keep their reservation and can still be completed.
        Returns the pending requests that were closed as a consequence.
        """
        note = clean_text(
            reason,
            field="reason",
            label="Reason",
            min_length=self.REASON_MIN_LENGTH,
            max_length=self.REASON_MAX_LENGTH,
        )
        if self.is_expired(today):
            raise InvalidStatusTransitionError("This donation has already expired.")
        if self.available_quantity <= 0:
            raise InvalidStatusTransitionError(
                "All of this donation is already allocated to approved requests, so there is "
                "nothing left to expire."
            )
        self._expired_manually = True
        self._expiry_note = note
        self._record(at, "marked_expired", f"Marked as expired: {note}", actor_id)
        return self.refresh_status(at, today, actor_id)

    def log_request_activity(
        self, at: datetime, action: str, message: str, actor_id: str | None = None
    ) -> None:
        """Called by FoodRequest so the donation's history shows request activity too."""
        self._record(at, action, message, actor_id)

    def _record(
        self, at: datetime, action: str, message: str, actor_id: str | None = None
    ) -> TimelineEvent:
        # Method overriding: extend the mixin's behaviour, then delegate with super().
        event = super()._record(at, action, message, actor_id)
        self._updated_at = max(self._updated_at, at)
        return event

    # -------------------------------------------- association management ----

    def attach_request(self, request: FoodRequest) -> None:
        """Register a request that points at this donation (keeps both sides in sync)."""
        if request.donation is not self:
            raise ValueError("The request belongs to a different donation.")
        if all(existing is not request for existing in self._requests):
            self._requests.append(request)

    def release_requests(self) -> None:
        """Before deletion: detach the (rejected) requests so they keep only their snapshot."""
        for request in self._requests:
            request.detach_donation()
        self._requests.clear()

    # ------------------------------------------------------- persistence ----

    def describe(self) -> str:
        return f"{self.format_quantity()} of {self.food_name} from {self._donor.name}"

    def to_record(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "donor_id": self.donor_id,
            "food_name": self._food.name,
            "category": self._food.category.value,
            "unit": self._food.unit.value,
            "quantity": self._quantity,
            "donation_date": self._donation_date.isoformat(),
            "expiry_date": self._expiry_date.isoformat(),
            "description": self._description,
            "pickup_address": self._pickup_address,
            "status": self._status.value,
            "expired_manually": self._expired_manually,
            "expiry_note": self._expiry_note,
            "created_at": format_datetime(self.created_at),
            "updated_at": format_datetime(self._updated_at),
            "timeline": self._timeline_records(),
        }

    @classmethod
    def from_record(cls, record: Mapping[str, Any], donor: Donor) -> FoodDonation:
        return cls(
            donor,
            FoodItem(record["food_name"], record["category"], record["unit"]),
            int(record["quantity"]),
            parse_date(str(record["donation_date"])),
            parse_date(str(record["expiry_date"])),
            description=record.get("description", ""),
            pickup_address=record.get("pickup_address", ""),
            status=record.get("status", DonationStatus.AVAILABLE.value),
            expired_manually=bool(record.get("expired_manually", False)),
            expiry_note=record.get("expiry_note", ""),
            updated_at=parse_datetime(str(record["updated_at"]))
            if record.get("updated_at")
            else None,
            entity_id=record["id"],
            created_at=parse_datetime(str(record["created_at"])),
            timeline=[TimelineEvent.from_record(item) for item in record.get("timeline", [])],
        )
