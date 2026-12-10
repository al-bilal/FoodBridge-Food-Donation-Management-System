"""Base class shared by the application services."""

from __future__ import annotations

from typing import TypeVar

from foodbridge.domain.enums import Permission
from foodbridge.domain.exceptions import PermissionDeniedError
from foodbridge.domain.manager import DonationManager
from foodbridge.domain.users import User
from foodbridge.services.unit_of_work import UnitOfWork

U = TypeVar("U", bound=User)


class Service:
    """Every service runs each public method inside one Unit of Work."""

    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    @staticmethod
    def _account(manager: DonationManager, user_id: str, expected: type[U]) -> U:
        """Load the acting user from *this* transaction and check its type.

        The API already checked the role, but the services check again (defence in
        depth), so business rules hold no matter who calls them.
        """
        user = manager.get_user(user_id)
        if not isinstance(user, expected):
            raise PermissionDeniedError(f"This action needs a {expected.__name__.lower()} account.")
        return user

    @staticmethod
    def _require(user: User, permission: Permission, action: str) -> None:
        user.require(permission, action)
