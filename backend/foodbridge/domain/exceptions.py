"""Custom exception hierarchy for FoodBridge business rules.

Every rule violation raises a subclass of :class:`FoodBridgeError`. Because the
classes form an inheritance tree, callers can choose how specific to be::

    try:
        manager.approve_request(admin, request_id)
    except InsufficientQuantityError:      # one precise rule
        ...
    except ConflictError:                  # any state conflict
        ...
    except FoodBridgeError:                # any business error at all
        ...

The domain never mentions HTTP. The API layer maps these classes to status codes
(see ``foodbridge.api.errors``).
"""

from __future__ import annotations

from typing import ClassVar


class FoodBridgeError(Exception):
    """Root of every FoodBridge business error."""

    code: ClassVar[str] = "foodbridge_error"

    def __init__(self, message: str, *, field: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.field = field

    def to_dict(self) -> dict[str, str | None]:
        """Machine-readable form used in API error responses."""
        return {"code": self.code, "message": self.message, "field": self.field}


class ValidationError(FoodBridgeError):
    """Input that breaks a validation rule (empty name, negative quantity, bad date...)."""

    code = "validation_error"


class AuthenticationError(FoodBridgeError):
    """Wrong credentials, or a missing/expired session."""

    code = "authentication_failed"


class PermissionDeniedError(FoodBridgeError):
    """The user is signed in but is not allowed to perform the action."""

    code = "permission_denied"


class NotFoundError(FoodBridgeError):
    """A referenced user, donation or request does not exist."""

    code = "not_found"

    @classmethod
    def for_entity(cls, entity_name: str, entity_id: str) -> NotFoundError:
        """Alternative constructor producing a consistent message."""
        return cls(f"{entity_name} {entity_id} was not found.")


class ConflictError(FoodBridgeError):
    """The action conflicts with the current state of the data."""

    code = "conflict"


class DuplicateEmailError(ConflictError):
    code = "email_already_registered"


class DuplicateRequestError(ConflictError):
    code = "duplicate_request"


class InvalidStatusTransitionError(ConflictError):
    """E.g. approving a request twice, or completing a request that was never approved."""

    code = "invalid_status_transition"


class InsufficientQuantityError(ConflictError):
    """A request asks for more food than is still available."""

    code = "insufficient_quantity"


class DonationExpiredError(ConflictError):
    """The donation is past its expiry date (or was marked expired)."""

    code = "donation_expired"


class DonationLockedError(ConflictError):
    """The donation can no longer be edited or deleted (charities depend on it)."""

    code = "donation_locked"


class TooManyAttemptsError(FoodBridgeError):
    """Too many failed sign-in attempts in a short time (brute-force protection)."""

    code = "too_many_attempts"

    def __init__(self, message: str, *, retry_after_seconds: int) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


class StorageError(FoodBridgeError):
    """The persistence layer could not read or write data."""

    code = "storage_error"


class ConfigurationError(FoodBridgeError):
    """The application is misconfigured (for example, missing secrets in production)."""

    code = "configuration_error"
