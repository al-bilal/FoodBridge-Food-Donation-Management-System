"""Use cases for administrators: oversee users, donations and the request workflow."""

from __future__ import annotations

from dataclasses import dataclass

from foodbridge.domain.donation import FoodDonation
from foodbridge.domain.enums import DonationStatus, Permission, RequestStatus, Role
from foodbridge.domain.manager import DonationManager, Outcome
from foodbridge.domain.reports import AnalyticsReport, ReportGenerator
from foodbridge.domain.request import FoodRequest
from foodbridge.domain.users import Administrator, Charity, Donor, User
from foodbridge.domain.validation import coerce_enum
from foodbridge.services.base import Service


@dataclass(frozen=True, slots=True)
class UserActivity:
    """One account plus everything it has done on the platform."""

    user: User
    donations: list[FoodDonation]
    requests: list[FoodRequest]


class AdminService(Service):
    def _admin(
        self, manager: DonationManager, admin_id: str, permission: Permission, action: str
    ) -> Administrator:
        admin = self._account(manager, admin_id, Administrator)
        admin.require(permission, action)
        return admin

    # ------------------------------------------------------------------ users --

    def list_users(self, admin_id: str, *, role: str | None = None, query: str = "") -> list[User]:
        roles = (coerce_enum(Role, role, field="role", label="role"),) if role else ()
        with self._uow.read() as manager:
            self._admin(manager, admin_id, Permission.VIEW_ALL_USERS, "view accounts")
            return manager.users(*roles, query=query)

    def get_user(self, admin_id: str, user_id: str) -> UserActivity:
        with self._uow.read() as manager:
            self._admin(manager, admin_id, Permission.VIEW_ALL_USERS, "view accounts")
            user = manager.get_user(user_id)
            donations = manager.find_donations(donor=user) if isinstance(user, Donor) else []
            if isinstance(user, Charity):
                requests = manager.find_requests(charity=user)
            elif isinstance(user, Donor):
                requests = manager.find_requests(donor=user)
            else:
                requests = []
            return UserActivity(user=user, donations=donations, requests=requests)

    # -------------------------------------------------------------- donations --

    def list_donations(
        self,
        admin_id: str,
        *,
        status: str | None = None,
        query: str = "",
        category: str | None = None,
        sort: str = "newest",
    ) -> list[FoodDonation]:
        statuses = (
            (coerce_enum(DonationStatus, status, field="status", label="donation status"),)
            if status
            else ()
        )
        with self._uow.read() as manager:
            self._admin(manager, admin_id, Permission.MANAGE_ALL_DONATIONS, "view all donations")
            return manager.find_donations(*statuses, query=query, category=category, sort=sort)

    def get_donation(self, admin_id: str, donation_id: str) -> FoodDonation:
        with self._uow.read() as manager:
            self._admin(manager, admin_id, Permission.MANAGE_ALL_DONATIONS, "view donations")
            return manager.get_donation(donation_id)

    def expire_donation(
        self, admin_id: str, donation_id: str, reason: str
    ) -> Outcome[FoodDonation]:
        with self._uow.write() as manager:
            admin = self._admin(
                manager, admin_id, Permission.MANAGE_ALL_DONATIONS, "expire donations"
            )
            return manager.expire_donation(admin, donation_id, reason)

    def delete_donation(self, admin_id: str, donation_id: str) -> FoodDonation:
        with self._uow.write() as manager:
            admin = self._admin(
                manager, admin_id, Permission.MANAGE_ALL_DONATIONS, "remove donations"
            )
            return manager.delete_donation(admin, donation_id)

    # --------------------------------------------------------------- requests --

    def list_requests(
        self, admin_id: str, *, status: str | None = None, query: str = ""
    ) -> list[FoodRequest]:
        statuses = (
            (coerce_enum(RequestStatus, status, field="status", label="request status"),)
            if status
            else ()
        )
        with self._uow.read() as manager:
            self._admin(manager, admin_id, Permission.REVIEW_REQUESTS, "view all requests")
            return manager.find_requests(*statuses, query=query)

    def get_request(self, admin_id: str, request_id: str) -> FoodRequest:
        with self._uow.read() as manager:
            self._admin(manager, admin_id, Permission.REVIEW_REQUESTS, "view requests")
            return manager.get_request(request_id)

    def approve_request(self, admin_id: str, request_id: str) -> Outcome[FoodRequest]:
        with self._uow.write() as manager:
            admin = self._admin(manager, admin_id, Permission.REVIEW_REQUESTS, "approve requests")
            return manager.approve_request(admin, request_id)

    def reject_request(self, admin_id: str, request_id: str, reason: str) -> Outcome[FoodRequest]:
        with self._uow.write() as manager:
            admin = self._admin(manager, admin_id, Permission.REVIEW_REQUESTS, "reject requests")
            return manager.reject_request(admin, request_id, reason)

    def complete_request(self, admin_id: str, request_id: str) -> Outcome[FoodRequest]:
        with self._uow.write() as manager:
            admin = self._admin(manager, admin_id, Permission.REVIEW_REQUESTS, "complete requests")
            return manager.complete_request(admin, request_id)

    # ---------------------------------------------------------------- reports --

    def analytics(self, admin_id: str) -> AnalyticsReport:
        with self._uow.read() as manager:
            self._admin(manager, admin_id, Permission.VIEW_REPORTS, "view reports")
            return ReportGenerator(manager).analytics()

    def export(self, admin_id: str, dataset: str) -> tuple[list[str], list[list[str]]]:
        with self._uow.read() as manager:
            self._admin(manager, admin_id, Permission.VIEW_REPORTS, "export reports")
            return ReportGenerator(manager).export_table(dataset)
