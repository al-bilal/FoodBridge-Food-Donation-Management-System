"""Value objects.

A *value object* has no identity of its own: two instances holding the same
values are interchangeable, so ``==`` compares their contents. They are frozen
(immutable) dataclasses, which also makes them safe to share between objects.

They are used through **composition**: a ``FoodDonation`` *has a* ``FoodItem``
describing what is donated, and a ``User`` *has a* ``ContactInfo``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import ClassVar

from foodbridge.domain.enums import FoodCategory, FoodUnit
from foodbridge.domain.exceptions import ValidationError
from foodbridge.domain.validation import clean_text, coerce_enum


@dataclass(frozen=True, slots=True)
class FoodItem:
    """What is being donated: a named food, its category and its unit of measure."""

    NAME_MIN_LENGTH: ClassVar[int] = 2
    NAME_MAX_LENGTH: ClassVar[int] = 80

    name: str
    category: FoodCategory
    unit: FoodUnit

    def __post_init__(self) -> None:
        # Frozen dataclasses forbid normal assignment, so the cleaned values are
        # written with object.__setattr__ during construction only.
        object.__setattr__(
            self,
            "name",
            clean_text(
                self.name,
                field="food_name",
                label="Food name",
                min_length=self.NAME_MIN_LENGTH,
                max_length=self.NAME_MAX_LENGTH,
            ),
        )
        object.__setattr__(
            self,
            "category",
            coerce_enum(FoodCategory, self.category, field="category", label="food category"),
        )
        object.__setattr__(
            self, "unit", coerce_enum(FoodUnit, self.unit, field="unit", label="unit")
        )

    @classmethod
    def of(cls, name: str, category: FoodCategory | str, unit: FoodUnit | str) -> FoodItem:
        """Build a FoodItem from raw form values (strings are converted to enum members)."""
        return cls(
            name,
            coerce_enum(FoodCategory, category, field="category", label="food category"),
            coerce_enum(FoodUnit, unit, field="unit", label="unit"),
        )

    def format_quantity(self, amount: int) -> str:
        return self.unit.format_amount(amount)


@dataclass(frozen=True, slots=True)
class ContactInfo:
    """How to reach a user.

    The value object only checks the *format* of what is given. Whether a phone
    number and city are mandatory is a policy of each user class
    (``User.CONTACT_REQUIRED``), because administrators may not have them.
    """

    PHONE_PATTERN: ClassVar[re.Pattern[str]] = re.compile(r"^\+?[0-9][0-9 ()\-]{6,19}$")
    CITY_MAX_LENGTH: ClassVar[int] = 60
    ADDRESS_MAX_LENGTH: ClassVar[int] = 160

    phone: str = ""
    city: str = ""
    address: str = ""

    def __post_init__(self) -> None:
        phone = " ".join(str(self.phone or "").split())
        if phone and not self.PHONE_PATTERN.match(phone):
            raise ValidationError(
                "Enter a valid phone number (digits, spaces, dashes and an optional leading +).",
                field="phone",
            )
        city = clean_text(self.city, field="city", label="City", max_length=self.CITY_MAX_LENGTH)
        if city and len(city) < 2:
            raise ValidationError("City must be at least 2 characters long.", field="city")
        object.__setattr__(self, "phone", phone)
        object.__setattr__(self, "city", city)
        object.__setattr__(
            self,
            "address",
            clean_text(
                self.address, field="address", label="Address", max_length=self.ADDRESS_MAX_LENGTH
            ),
        )

    @property
    def is_complete(self) -> bool:
        """True when both a phone number and a city are present."""
        return bool(self.phone and self.city)
