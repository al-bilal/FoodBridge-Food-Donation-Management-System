"""Use cases for charities: discover donations, request food, follow their requests."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import ClassVar

from foodbridge.domain.donation import FoodDonation
from foodbridge.domain.enums import Permission, RequestStatus
from foodbridge.domain.exceptions import ValidationError
from foodbridge.domain.request import FoodRequest
from foodbridge.domain.users import Charity
from foodbridge.domain.validation import coerce_enum
from foodbridge.services.base import Service


@dataclass(frozen=True, slots=True)
class DonationView:
    """A donation as seen by one charity, together with that charity's own requests for it."""

    donation: FoodDonation
    my_requests: list[FoodRequest]
    can_request: bool


class CharityService(Service):
    SCOPES: ClassVar[Mapping[str, tuple[RequestStatus, ...]]] = MappingProxyType(
        {
            "active": (RequestStatus.PENDING, RequestStatus.APPROVED),
            "history": (RequestStatus.COMPLETED, RequestStatus.REJECTED),
            "all": (),
        }
    )

    def browse(
        self,
        charity_id: str,
        *,
        query: str = "",
        category: str | None = None,
        sort: str = "expiry",
    ) -> list[FoodDonation]:
        with self._uow.read() as manager:
            charity = self._account(manager, charity_id, Charity)
            charity.require(Permission.BROWSE_DONATIONS, "browse donations")
            return manager.browse_donations(query=query, category=category, sort=sort)

    def view_donation(self, charity_id: str, donation_id: str) -> DonationView:
        with self._uow.read() as manager:
            charity = self._account(manager, charity_id, Charity)
            donation = manager.get_donation_for(charity, donation_id)
            mine = [request for request in donation.requests if request.charity == charity]
            has_pending = any(request.status is RequestStatus.PENDING for request in mine)
            return DonationView(
                donation=donation,
                my_requests=sorted(mine, key=lambda request: request.created_at, reverse=True),
                can_request=donation.accepts_requests(manager.today()) and not has_pending,
            )

    def submit_request(
        self, charity_id: str, donation_id: str, quantity: int, note: str = ""
    ) -> FoodRequest:
        with self._uow.write() as manager:
            charity = self._account(manager, charity_id, Charity)
            return manager.submit_request(charity, donation_id, quantity, note)

    def list_requests(
        self,
        charity_id: str,
        *,
        scope: str = "all",
        status: str | None = None,
        query: str = "",
    ) -> list[FoodRequest]:
        if status:
            statuses: tuple[RequestStatus, ...] = (
                coerce_enum(RequestStatus, status, field="status", label="request status"),
            )
        else:
            try:
                statuses = self.SCOPES[scope]
            except KeyError:
                raise ValidationError(f"Unknown list scope '{scope}'.", field="scope") from None
        with self._uow.read() as manager:
            charity = self._account(manager, charity_id, Charity)
            charity.require(Permission.VIEW_OWN_REQUESTS, "view requests")
            return manager.find_requests(*statuses, charity=charity, query=query)

    def get_request(self, charity_id: str, request_id: str) -> FoodRequest:
        with self._uow.read() as manager:
            charity = self._account(manager, charity_id, Charity)
            return manager.get_request_for(charity, request_id)
