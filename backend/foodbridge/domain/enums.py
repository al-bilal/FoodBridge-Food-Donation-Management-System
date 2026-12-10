"""Enumerations shared by the whole FoodBridge domain.

`LabeledEnum` is a small, justified use of ``__new__``: every member is an
immutable ``str`` (so it serialises to JSON as plain text), and immutable objects
must receive their extra data (here, a human-readable label) while they are being
*created* -- that is, in ``__new__`` -- because by the time ``__init__`` would run
the string value can no longer be changed.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Self


class LabeledEnum(StrEnum):
    """A string enumeration whose members also carry a display label.

    Each member is declared as ``(value, label)``; the overridden ``__new__`` splits
    the pair, so ``FoodUnit.KILOGRAMS == "kg"`` and ``FoodUnit.KILOGRAMS.label == "Kilograms"``.
    """

    label: str

    def __new__(cls, value: str, label: str) -> Self:
        member = str.__new__(cls, value)
        member._value_ = value
        member.label = label
        return member

    @classmethod
    def from_value(cls, value: str) -> Self:
        """Find a member by its stored value: ``Role.from_value("donor") is Role.DONOR``."""
        for member in cls:
            if member.value == value:
                return member
        raise ValueError(f"{value!r} is not a valid {cls.__name__}.")

    @classmethod
    def choices(cls) -> list[dict[str, str]]:
        """Return every member as a ``{"value", "label"}`` pair (used by forms)."""
        return [{"value": member.value, "label": member.label} for member in cls]


class Role(LabeledEnum):
    """The three kinds of FoodBridge account."""

    DONOR = ("donor", "Donor")
    CHARITY = ("charity", "Charity")
    ADMINISTRATOR = ("administrator", "Administrator")


class DonationStatus(LabeledEnum):
    """Lifecycle of a food donation (derived from quantities, requests and dates)."""

    AVAILABLE = ("available", "Available")
    PARTIALLY_REQUESTED = ("partially_requested", "Partially Requested")
    FULLY_REQUESTED = ("fully_requested", "Fully Requested")
    COMPLETED = ("completed", "Completed")
    EXPIRED = ("expired", "Expired")

    @property
    def is_open(self) -> bool:
        """True while charities can still request part of the donation."""
        return self in (DonationStatus.AVAILABLE, DonationStatus.PARTIALLY_REQUESTED)

    @property
    def is_closed(self) -> bool:
        """True once the donation has reached an end state."""
        return self in (DonationStatus.COMPLETED, DonationStatus.EXPIRED)


class RequestStatus(LabeledEnum):
    """Lifecycle of a charity's request for part of a donation."""

    PENDING = ("pending", "Pending")
    APPROVED = ("approved", "Approved")
    REJECTED = ("rejected", "Rejected")
    COMPLETED = ("completed", "Completed")

    @property
    def holds_stock(self) -> bool:
        """Approved and completed requests consume part of the donated quantity."""
        return self in (RequestStatus.APPROVED, RequestStatus.COMPLETED)

    @property
    def is_active(self) -> bool:
        """Pending, approved or completed: the request still matters to the donation."""
        return self is not RequestStatus.REJECTED

    @property
    def is_final(self) -> bool:
        return self in (RequestStatus.REJECTED, RequestStatus.COMPLETED)


class FoodCategory(LabeledEnum):
    """Food categories used for browsing and reporting."""

    PREPARED_MEALS = ("prepared_meals", "Prepared Meals")
    BAKERY = ("bakery", "Bakery")
    FRESH_PRODUCE = ("fresh_produce", "Fresh Produce")
    DAIRY_EGGS = ("dairy_eggs", "Dairy & Eggs")
    MEAT_FISH = ("meat_fish", "Meat & Fish")
    GRAINS_PULSES = ("grains_pulses", "Grains & Pulses")
    PACKAGED_FOOD = ("packaged_food", "Packaged Food")
    BEVERAGES = ("beverages", "Beverages")


class FoodUnit(LabeledEnum):
    """Units a donation can be measured in. Quantities are always whole numbers."""

    MEALS = ("meals", "Meals")
    KILOGRAMS = ("kg", "Kilograms")
    LITRES = ("litres", "Litres")
    ITEMS = ("items", "Items")

    def format_amount(self, amount: int) -> str:
        """Format an amount with this unit, e.g. ``"1 meal"``, ``"30 meals"``, ``"12 kg"``."""
        if self is FoodUnit.KILOGRAMS:
            return f"{amount:,} kg"
        word = str(self.value)
        if amount == 1:
            word = word[:-1]  # meals -> meal, litres -> litre, items -> item
        return f"{amount:,} {word}"


class DonorType(LabeledEnum):
    """What kind of donor an account represents."""

    INDIVIDUAL = ("individual", "Individual")
    RESTAURANT = ("restaurant", "Restaurant")
    GROCERY = ("grocery", "Grocery Store")
    HOTEL = ("hotel", "Hotel")
    CATERER = ("caterer", "Caterer / Banquet")
    BAKERY = ("bakery", "Bakery")
    OTHER = ("other", "Other Organisation")


class Permission(LabeledEnum):
    """Fine-grained capabilities. Each user class declares the set it grants."""

    CREATE_DONATION = ("donation:create", "Create donations")
    MANAGE_OWN_DONATIONS = ("donation:manage_own", "Manage own donations")
    VIEW_INCOMING_REQUESTS = ("request:view_incoming", "View requests for own donations")
    BROWSE_DONATIONS = ("donation:browse", "Browse available donations")
    SUBMIT_REQUEST = ("request:submit", "Submit food requests")
    VIEW_OWN_REQUESTS = ("request:view_own", "View own requests")
    REVIEW_REQUESTS = ("request:review", "Approve, reject and complete requests")
    MANAGE_ALL_DONATIONS = ("donation:manage_all", "Manage every donation")
    VIEW_ALL_USERS = ("user:view_all", "View every account")
    VIEW_REPORTS = ("report:view", "View reports and statistics")
