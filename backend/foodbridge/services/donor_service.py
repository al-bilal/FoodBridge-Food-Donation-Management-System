"""Use cases for donors: list, create, edit, expire and delete donations; see requests."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from types import MappingProxyType
from typing import ClassVar

from foodbridge.domain.donation import FoodDonation
from foodbridge.domain.enums import DonationStatus, Permission, RequestStatus
from foodbridge.domain.exceptions import PermissionDeniedError, ValidationError
from foodbridge.domain.manager import DonationManager, Outcome
from foodbridge.domain.request import FoodRequest
from foodbridge.domain.users import Donor
from foodbridge.domain.validation import coerce_enum
from foodbridge.services.base import Service


class DonorService(Service):
    SCOPES: ClassVar[Mapping[str, tuple[DonationStatus, ...]]] = MappingProxyType(
        {
            "active": (
                DonationStatus.AVAILABLE,
                DonationStatus.PARTIALLY_REQUESTED,
                DonationStatus.FULLY_REQUESTED,
            ),
            "history": (DonationStatus.COMPLETED, DonationStatus.EXPIRED),
            "all": (),
        }
    )

    @classmethod
    def _statuses(cls, scope: str, status: str | None) -> tuple[DonationStatus, ...]:
        if status:
            return (coerce_enum(DonationStatus, status, field="status", label="donation status"),)
        try:
            return cls.SCOPES[scope]
        except KeyError:
            raise ValidationError(f"Unknown list scope '{scope}'.", field="scope") from None

    def _owned(self, manager: DonationManager, donor_id: str, donation_id: str) -> FoodDonation:
        donor = self._account(manager, donor_id, Donor)
        donation = manager.get_donation(donation_id)
        if donation.donor != donor:
            raise PermissionDeniedError("You can only view your own donations.")
        return donation

    # ------------------------------------------------------------------ reads --

    def list_donations(
        self,
        donor_id: str,
        *,
        scope: str = "all",
        status: str | None = None,
        query: str = "",
        category: str | None = None,
        sort: str = "newest",
    ) -> list[FoodDonation]:
        statuses = self._statuses(scope, status)
        with self._uow.read() as manager:
            donor = self._account(manager, donor_id, Donor)
            return manager.find_donations(
                *statuses, query=query, category=category, donor=donor, sort=sort
            )

    def get_donation(self, donor_id: str, donation_id: str) -> FoodDonation:
        with self._uow.read() as manager:
            return self._owned(manager, donor_id, donation_id)

    def get_request(self, donor_id: str, request_id: str) -> FoodRequest:
        with self._uow.read() as manager:
            donor = self._account(manager, donor_id, Donor)
            return manager.get_request_for(donor, request_id)

    def incoming_requests(
        self, donor_id: str, *, status: str | None = None, query: str = ""
    ) -> list[FoodRequest]:
        statuses = (
            (coerce_enum(RequestStatus, status, field="status", label="request status"),)
            if status
            else ()
        )
        with self._uow.read() as manager:
            donor = self._account(manager, donor_id, Donor)
            donor.require(Permission.VIEW_INCOMING_REQUESTS, "view incoming requests")
            return manager.find_requests(*statuses, donor=donor, query=query)

    # ----------------------------------------------------------------- writes --

    def create_donation(
        self,
        donor_id: str,
        *,
        food_name: str,
        category: str,
        unit: str,
        quantity: int,
        donation_date: date,
        expiry_date: date,
        description: str = "",
        pickup_address: str = "",
    ) -> FoodDonation:
        with self._uow.write() as manager:
            donor = self._account(manager, donor_id, Donor)
            return manager.create_donation(
                donor,
                food_name=food_name,
                category=category,
                unit=unit,
                quantity=quantity,
                donation_date=donation_date,
                expiry_date=expiry_date,
                description=description,
                pickup_address=pickup_address,
            )

    def update_donation(
        self,
        donor_id: str,
        donation_id: str,
        *,
        food_name: str | None = None,
        category: str | None = None,
        unit: str | None = None,
        quantity: int | None = None,
        donation_date: date | None = None,
        expiry_date: date | None = None,
        description: str | None = None,
        pickup_address: str | None = None,
    ) -> FoodDonation:
        with self._uow.write() as manager:
            donor = self._account(manager, donor_id, Donor)
            return manager.update_donation(
                donor,
                donation_id,
                food_name=food_name,
                category=category,
                unit=unit,
                quantity=quantity,
                donation_date=donation_date,
                expiry_date=expiry_date,
                description=description,
                pickup_address=pickup_address,
            )

    def delete_donation(self, donor_id: str, donation_id: str) -> FoodDonation:
        with self._uow.write() as manager:
            donor = self._account(manager, donor_id, Donor)
            return manager.delete_donation(donor, donation_id)

    def expire_donation(
        self, donor_id: str, donation_id: str, reason: str
    ) -> Outcome[FoodDonation]:
        with self._uow.write() as manager:
            donor = self._account(manager, donor_id, Donor)
            return manager.expire_donation(donor, donation_id, reason)
