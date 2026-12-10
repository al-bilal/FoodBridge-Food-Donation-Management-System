"""User accounts.

Inheritance structure::

    Entity                    (abstract root: id, created_at, equality)
      └── User                (abstract: name, email, password, contact, permissions)
            ├── Donor         ┐
            ├── Charity       ├ hierarchical inheritance (three children of User)
            └── Administrator ┘

``Entity → User → Donor`` is also *multilevel* inheritance.

Encapsulation levels used here:

* public      ``user.name``             – a property with validation in its setter
* protected   ``user._email``           – internal; only domain classes touch it
* private     ``user.__password_hash``  – name-mangled to ``_User__password_hash`` so
                                          even subclasses cannot read it by accident.
                                          The hash is only ever *used* through
                                          ``verify_password()`` / ``change_password()``.
"""

from __future__ import annotations

import re
from abc import abstractmethod
from collections.abc import Mapping
from dataclasses import replace
from datetime import datetime
from typing import TYPE_CHECKING, Any, ClassVar, Protocol

from foodbridge.domain.base import Entity
from foodbridge.domain.clock import format_datetime, parse_datetime
from foodbridge.domain.enums import DonorType, Permission, Role
from foodbridge.domain.exceptions import PermissionDeniedError, ValidationError
from foodbridge.domain.validation import clean_text, coerce_enum
from foodbridge.domain.values import ContactInfo

if TYPE_CHECKING:
    from foodbridge.domain.reports import ReportGenerator


class PasswordHashing(Protocol):
    """What the domain needs from a password hasher (structural typing / duck typing)."""

    def hash(self, password: str) -> str: ...

    def verify(self, password: str, encoded: str) -> bool: ...


class User(Entity):
    """Abstract base class for every account."""

    ID_PREFIX: ClassVar[str] = "USR"
    ROLE: ClassVar[Role]
    SELF_REGISTRATION: ClassVar[bool] = False
    CONTACT_REQUIRED: ClassVar[bool] = True
    PERMISSIONS: ClassVar[frozenset[Permission]] = frozenset()
    PROFILE_FIELDS: ClassVar[tuple[str, ...]] = ()  # role-specific constructor arguments

    NAME_MIN_LENGTH: ClassVar[int] = 2
    NAME_MAX_LENGTH: ClassVar[int] = 80
    PASSWORD_MIN_LENGTH: ClassVar[int] = 8
    PASSWORD_MAX_LENGTH: ClassVar[int] = 128
    EMAIL_MAX_LENGTH: ClassVar[int] = 254
    EMAIL_PATTERN: ClassVar[re.Pattern[str]] = re.compile(
        r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}$"
    )

    # Class variable shared by the whole hierarchy: role -> concrete class.
    # Filled automatically by __init_subclass__ when each subclass is defined.
    _registry: ClassVar[dict[Role, type[User]]] = {}

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        role = cls.__dict__.get("ROLE")
        if isinstance(role, Role):
            User._registry[role] = cls

    def __init__(
        self,
        name: str,
        email: str,
        password_hash: str,
        contact: ContactInfo | None = None,
        *,
        entity_id: str | None = None,
        created_at: datetime | None = None,
        session_version: int = 1,
    ) -> None:
        super().__init__(entity_id=entity_id, created_at=created_at)
        if not password_hash:
            raise ValidationError("A password is required.", field="password")
        self.name = name  # assignment goes through the validating property setter
        self._email = self.normalize_email(email)
        self.__password_hash = password_hash
        self.contact = contact if contact is not None else ContactInfo()
        self._session_version = session_version

    # ------------------------------------------------------------ properties --

    @property
    def name(self) -> str:
        return self._name

    @name.setter
    def name(self, value: str) -> None:
        self._name = self.clean_name(value)

    @property
    def email(self) -> str:
        """Read-only: the email is the login identifier and must stay unique."""
        return self._email

    @property
    def contact(self) -> ContactInfo:
        return self._contact

    @contact.setter
    def contact(self, value: ContactInfo) -> None:
        if not isinstance(value, ContactInfo):
            raise TypeError("contact must be a ContactInfo instance")
        if self.CONTACT_REQUIRED and not value.phone:
            raise ValidationError("Phone number is required.", field="phone")
        if self.CONTACT_REQUIRED and not value.city:
            raise ValidationError("City is required.", field="city")
        self._contact = value

    @property
    def role(self) -> Role:
        return self.ROLE

    @property
    def permissions(self) -> frozenset[Permission]:
        return self.PERMISSIONS

    @property
    def session_version(self) -> int:
        """Increases when the password changes, invalidating older sessions."""
        return self._session_version

    # ----------------------------------------------------------- behaviour ---

    def can(self, permission: Permission) -> bool:
        return permission in self.PERMISSIONS

    def require(self, permission: Permission, action: str) -> None:
        """Raise :class:`PermissionDeniedError` unless this user holds ``permission``."""
        if not self.can(permission):
            raise PermissionDeniedError(f"{self.role.label} accounts cannot {action}.")

    def update_profile(
        self,
        *,
        name: str | None = None,
        phone: str | None = None,
        city: str | None = None,
        address: str | None = None,
    ) -> list[str]:
        """Change profile details. ``None`` (the default) means "leave unchanged".

        Everything is validated *before* anything is assigned, so a failed update
        never leaves the object half-changed. Returns the names of changed fields.
        """
        new_name = self.clean_name(name) if name is not None else self._name
        new_contact = replace(
            self._contact,
            phone=self._contact.phone if phone is None else phone,
            city=self._contact.city if city is None else city,
            address=self._contact.address if address is None else address,
        )
        changed = [
            field
            for field, before, after in (
                ("name", self._name, new_name),
                ("phone", self._contact.phone, new_contact.phone),
                ("city", self._contact.city, new_contact.city),
                ("address", self._contact.address, new_contact.address),
            )
            if before != after
        ]
        self.contact = new_contact
        self._name = new_name
        return changed

    # ------------------------------------------------- password encapsulation --

    def verify_password(self, candidate: str, hasher: PasswordHashing) -> bool:
        return hasher.verify(candidate, self.__password_hash)

    def change_password(self, current: str, new: str, hasher: PasswordHashing) -> None:
        """The only way to replace the private password hash."""
        if not self.verify_password(current, hasher):
            # A form error, not an authentication failure: the user is signed in and
            # simply typed the wrong current password.
            raise ValidationError("Your current password is incorrect.", field="current_password")
        if current == new:
            raise ValidationError(
                "Choose a new password that differs from the current one.", field="new_password"
            )
        self.validate_password_strength(new, field="new_password")
        self.__password_hash = hasher.hash(new)
        self._session_version += 1

    # -------------------------------------------------------- static methods --

    @staticmethod
    def normalize_email(email: str) -> str:
        """Trim and lower-case an email address, rejecting invalid ones."""
        cleaned = str(email or "").strip().lower()
        if not cleaned:
            raise ValidationError("Email address is required.", field="email")
        if len(cleaned) > User.EMAIL_MAX_LENGTH or not User.EMAIL_PATTERN.match(cleaned):
            raise ValidationError("Enter a valid email address.", field="email")
        return cleaned

    @staticmethod
    def validate_password_strength(password: str, field: str = "password") -> None:
        """Password policy: 8–128 characters with at least one letter and one digit."""
        if not password:
            raise ValidationError("Password is required.", field=field)
        if len(password) < User.PASSWORD_MIN_LENGTH:
            raise ValidationError(
                f"Password must be at least {User.PASSWORD_MIN_LENGTH} characters long.",
                field=field,
            )
        if len(password) > User.PASSWORD_MAX_LENGTH:
            raise ValidationError(
                f"Password must be at most {User.PASSWORD_MAX_LENGTH} characters long.",
                field=field,
            )
        if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
            raise ValidationError(
                "Password must contain at least one letter and one number.", field=field
            )

    @classmethod
    def clean_name(cls, value: object) -> str:
        return clean_text(
            value,
            field="name",
            label="Name",
            min_length=cls.NAME_MIN_LENGTH,
            max_length=cls.NAME_MAX_LENGTH,
        )

    # ----------------------------------------------------- factory methods --

    @classmethod
    def class_for_role(cls, role: Role | str) -> type[User]:
        """Look up the concrete class registered for ``role``."""
        try:
            return cls._registry[Role.from_value(role)]
        except (KeyError, ValueError):
            raise ValidationError(f"Unknown account type: {role}.", field="role") from None

    @classmethod
    def from_record(cls, record: Mapping[str, Any]) -> User:
        """Rebuild the right subclass from a stored record (factory method)."""
        user_cls = cls.class_for_role(str(record["role"]))
        kwargs: dict[str, Any] = {
            "name": record["name"],
            "email": record["email"],
            "password_hash": record["password_hash"],
            "contact": ContactInfo(
                phone=record.get("phone", ""),
                city=record.get("city", ""),
                address=record.get("address", ""),
            ),
            "entity_id": record["id"],
            "created_at": parse_datetime(str(record["created_at"])),
            "session_version": int(record.get("session_version", 1)),
        }
        kwargs.update(user_cls._profile_from_record(record))
        return user_cls(**kwargs)

    @classmethod
    def _profile_from_record(cls, record: Mapping[str, Any]) -> dict[str, Any]:
        """Hook for subclasses to read their extra fields (template method)."""
        return {}

    def to_record(self) -> dict[str, Any]:
        """Persistence record. Never send this to a browser: it contains the hash."""
        return {
            "id": self.id,
            "role": self.role.value,
            "name": self._name,
            "email": self._email,
            "password_hash": self.__password_hash,
            "phone": self._contact.phone,
            "city": self._contact.city,
            "address": self._contact.address,
            "created_at": format_datetime(self.created_at),
            "session_version": self._session_version,
        }

    # ------------------------------------------------------ polymorphism ----

    @abstractmethod
    def build_dashboard(self, reports: ReportGenerator) -> Any:
        """Return this user's dashboard. Each role overrides it with its own view."""


class Donor(User):
    """A person or business that gives away surplus food."""

    ID_PREFIX = "DNR"
    ROLE = Role.DONOR
    SELF_REGISTRATION = True
    PROFILE_FIELDS = ("donor_type",)
    PERMISSIONS = frozenset(
        {
            Permission.CREATE_DONATION,
            Permission.MANAGE_OWN_DONATIONS,
            Permission.VIEW_INCOMING_REQUESTS,
        }
    )

    def __init__(
        self, *args: Any, donor_type: DonorType | str = DonorType.INDIVIDUAL, **kwargs: Any
    ) -> None:
        super().__init__(*args, **kwargs)
        self.donor_type = donor_type

    @property
    def donor_type(self) -> DonorType:
        return self._donor_type

    @donor_type.setter
    def donor_type(self, value: DonorType | str) -> None:
        self._donor_type = coerce_enum(DonorType, value, field="donor_type", label="donor type")

    def describe(self) -> str:
        return f"{self.name} ({self.donor_type.label} donor)"

    def build_dashboard(self, reports: ReportGenerator) -> Any:
        return reports.donor_dashboard(self)

    @classmethod
    def _profile_from_record(cls, record: Mapping[str, Any]) -> dict[str, Any]:
        return {"donor_type": record.get("donor_type", DonorType.INDIVIDUAL.value)}

    def to_record(self) -> dict[str, Any]:
        record = super().to_record()  # extend the parent's record instead of repeating it
        record["donor_type"] = self.donor_type.value
        return record


class Charity(User):
    """A registered charity organisation that requests food for the people it serves."""

    ID_PREFIX = "CHR"
    ROLE = Role.CHARITY
    SELF_REGISTRATION = True
    PROFILE_FIELDS = ("registration_number",)
    PERMISSIONS = frozenset(
        {Permission.BROWSE_DONATIONS, Permission.SUBMIT_REQUEST, Permission.VIEW_OWN_REQUESTS}
    )
    REGISTRATION_PATTERN: ClassVar[re.Pattern[str]] = re.compile(r"^[A-Z0-9][A-Z0-9\-/]{3,29}$")

    def __init__(self, *args: Any, registration_number: str = "", **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.registration_number = registration_number

    @property
    def registration_number(self) -> str:
        return self._registration_number

    @registration_number.setter
    def registration_number(self, value: str) -> None:
        cleaned = str(value or "").strip().upper()
        if not cleaned:
            raise ValidationError(
                "The charity registration number is required.", field="registration_number"
            )
        if not self.REGISTRATION_PATTERN.match(cleaned):
            raise ValidationError(
                "Registration number must be 4–30 letters, digits, '-' or '/'.",
                field="registration_number",
            )
        self._registration_number = cleaned

    def describe(self) -> str:
        return f"{self.name} (Charity, reg. {self.registration_number})"

    def build_dashboard(self, reports: ReportGenerator) -> Any:
        return reports.charity_dashboard(self)

    @classmethod
    def _profile_from_record(cls, record: Mapping[str, Any]) -> dict[str, Any]:
        return {"registration_number": record["registration_number"]}

    def to_record(self) -> dict[str, Any]:
        record = super().to_record()
        record["registration_number"] = self.registration_number
        return record


class Administrator(User):
    """Platform operator. Can never be created through public registration."""

    ID_PREFIX = "ADM"
    ROLE = Role.ADMINISTRATOR
    SELF_REGISTRATION = False
    CONTACT_REQUIRED = False
    PERMISSIONS = frozenset(
        {
            Permission.REVIEW_REQUESTS,
            Permission.MANAGE_ALL_DONATIONS,
            Permission.VIEW_ALL_USERS,
            Permission.VIEW_REPORTS,
        }
    )

    def describe(self) -> str:
        return f"{self.name} (Administrator)"

    def build_dashboard(self, reports: ReportGenerator) -> Any:
        return reports.admin_dashboard()
