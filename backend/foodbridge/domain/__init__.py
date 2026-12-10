"""The FoodBridge domain model: pure Python classes, no web framework or database code.

Import the main classes from here, e.g. ``from foodbridge.domain import FoodDonation``.
"""

from foodbridge.domain.base import Entity, TimelineEvent, TimelineMixin
from foodbridge.domain.clock import Clock, FixedClock, SystemClock
from foodbridge.domain.donation import FoodDonation
from foodbridge.domain.enums import (
    DonationStatus,
    DonorType,
    FoodCategory,
    FoodUnit,
    LabeledEnum,
    Permission,
    RequestStatus,
    Role,
)
from foodbridge.domain.exceptions import (
    AuthenticationError,
    ConfigurationError,
    ConflictError,
    DonationExpiredError,
    DonationLockedError,
    DuplicateEmailError,
    DuplicateRequestError,
    FoodBridgeError,
    InsufficientQuantityError,
    InvalidStatusTransitionError,
    NotFoundError,
    PermissionDeniedError,
    StorageError,
    TooManyAttemptsError,
    ValidationError,
)
from foodbridge.domain.manager import DonationManager, Outcome
from foodbridge.domain.reports import ReportGenerator
from foodbridge.domain.request import DonationSnapshot, FoodRequest
from foodbridge.domain.users import Administrator, Charity, Donor, PasswordHashing, User
from foodbridge.domain.values import ContactInfo, FoodItem

__all__ = [
    "Administrator",
    "AuthenticationError",
    "Charity",
    "Clock",
    "ConfigurationError",
    "ConflictError",
    "ContactInfo",
    "DonationExpiredError",
    "DonationLockedError",
    "DonationManager",
    "DonationSnapshot",
    "DonationStatus",
    "Donor",
    "DonorType",
    "DuplicateEmailError",
    "DuplicateRequestError",
    "Entity",
    "FixedClock",
    "FoodBridgeError",
    "FoodCategory",
    "FoodDonation",
    "FoodItem",
    "FoodRequest",
    "FoodUnit",
    "InsufficientQuantityError",
    "InvalidStatusTransitionError",
    "LabeledEnum",
    "NotFoundError",
    "Outcome",
    "PasswordHashing",
    "Permission",
    "PermissionDeniedError",
    "ReportGenerator",
    "RequestStatus",
    "Role",
    "StorageError",
    "SystemClock",
    "TimelineEvent",
    "TimelineMixin",
    "TooManyAttemptsError",
    "User",
    "ValidationError",
]
