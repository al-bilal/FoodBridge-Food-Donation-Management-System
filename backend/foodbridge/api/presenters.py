"""Presenters: turn domain objects into response models for one particular viewer.

What a viewer may see is decided here, in one place:

* a donor's phone, email and pickup address are shown to a charity only after one
  of its requests for that donation is approved;
* a charity's contact details are shown to a donor only for approved requests;
* charities do not see which *other* charities requested a donation;
* action flags (``can_edit``, ``can_approve``...) mirror the domain rules, so the
  frontend never has to re-implement them.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import date
from typing import Any, ClassVar, TypeVar

from foodbridge.api import schemas
from foodbridge.domain.base import TimelineEvent
from foodbridge.domain.donation import FoodDonation
from foodbridge.domain.enums import FoodUnit, LabeledEnum, Permission, RequestStatus
from foodbridge.domain.manager import Outcome
from foodbridge.domain.reports import (
    ActivityItem,
    AdminDashboard,
    AnalyticsReport,
    CharityDashboard,
    DonorDashboard,
    Leader,
    Overview,
    PublicImpact,
    UnitTotals,
)
from foodbridge.domain.request import FoodRequest
from foodbridge.domain.users import Charity, Donor, User

E = TypeVar("E", bound=LabeledEnum)


class Presenter:
    """Builds API responses for one viewer at one moment (``today``)."""

    CHARITY_VISIBLE_EVENTS: ClassVar[frozenset[str]] = frozenset(
        {"created", "updated", "status_changed", "marked_expired"}
    )

    def __init__(
        self, viewer: User | None, today: date, protected_emails: frozenset[str] = frozenset()
    ) -> None:
        self._viewer = viewer
        self._today = today
        self._protected = protected_emails

    # --------------------------------------------------------------- helpers --

    @property
    def _is_admin(self) -> bool:
        return self._viewer is not None and self._viewer.can(Permission.MANAGE_ALL_DONATIONS)

    def _owns(self, donation: FoodDonation) -> bool:
        return self._viewer is not None and donation.donor == self._viewer

    @staticmethod
    def _counts(counts: Mapping[E, int]) -> list[schemas.CountOut]:
        return [
            schemas.CountOut(value=key.value, label=key.label, count=value)
            for key, value in counts.items()
        ]

    @staticmethod
    def _quantities(amounts: Mapping[FoodUnit, int]) -> list[schemas.QuantityOut]:
        return [
            schemas.QuantityOut(
                unit=unit.value,
                label=unit.label,
                amount=amount,
                formatted=unit.format_amount(amount),
            )
            for unit, amount in amounts.items()
            if amount
        ]

    @staticmethod
    def _timeline(events: Iterable[TimelineEvent]) -> list[schemas.TimelineEventOut]:
        return [
            schemas.TimelineEventOut(at=event.at, action=event.action, message=event.message)
            for event in events
        ]

    @staticmethod
    def _contact(user: User) -> schemas.ContactOut:
        return schemas.ContactOut(
            name=user.name, phone=user.contact.phone, email=user.email, address=user.contact.address
        )

    @staticmethod
    def donor_party(donor: Donor) -> schemas.PartyOut:
        return schemas.PartyOut(
            id=donor.id, name=donor.name, city=donor.contact.city, detail=donor.donor_type.label
        )

    @staticmethod
    def charity_party(charity: Charity) -> schemas.PartyOut:
        return schemas.PartyOut(
            id=charity.id,
            name=charity.name,
            city=charity.contact.city,
            detail=f"Reg. no. {charity.registration_number}",
        )

    # ----------------------------------------------------------------- users --

    def user(self, user: User) -> schemas.UserOut:
        return schemas.UserOut(
            id=user.id,
            role=user.role.value,
            role_label=user.role.label,
            name=user.name,
            email=user.email,
            phone=user.contact.phone,
            city=user.contact.city,
            address=user.contact.address,
            created_at=user.created_at,
            donor_type=user.donor_type.value if isinstance(user, Donor) else None,
            donor_type_label=user.donor_type.label if isinstance(user, Donor) else None,
            registration_number=user.registration_number if isinstance(user, Charity) else None,
            permissions=sorted(permission.value for permission in user.permissions),
            is_demo_account=user.email in self._protected,
        )

    # ------------------------------------------------------------- donations --

    def _donation_actions(self, donation: FoodDonation) -> schemas.DonationActionsOut:
        today = self._today
        if self._owns(donation):
            return schemas.DonationActionsOut(
                can_edit=donation.can_edit(today),
                can_delete=donation.can_delete(),
                can_expire=donation.can_mark_expired(today),
            )
        if self._is_admin:
            return schemas.DonationActionsOut(
                can_delete=donation.can_delete(), can_expire=donation.can_mark_expired(today)
            )
        viewer = self._viewer
        if viewer is not None and viewer.can(Permission.SUBMIT_REQUEST):
            waiting = any(
                request.charity == viewer and request.status is RequestStatus.PENDING
                for request in donation.requests
            )
            return schemas.DonationActionsOut(
                can_request=donation.accepts_requests(today) and not waiting
            )
        return schemas.DonationActionsOut()

    def donation(self, donation: FoodDonation) -> schemas.DonationOut:
        return schemas.DonationOut(**self._donation_fields(donation))

    def _donation_fields(self, donation: FoodDonation) -> dict[str, Any]:
        return {
            "id": donation.id,
            "food_name": donation.food_name,
            "category": donation.category.value,
            "category_label": donation.category.label,
            "unit": donation.unit.value,
            "unit_label": donation.unit.label,
            "quantity": donation.quantity,
            "allocated_quantity": donation.allocated_quantity,
            "delivered_quantity": donation.delivered_quantity,
            "pending_quantity": donation.pending_quantity,
            "available_quantity": donation.available_quantity,
            "donation_date": donation.donation_date,
            "expiry_date": donation.expiry_date,
            "days_until_expiry": donation.days_until_expiry(self._today),
            "status": donation.status.value,
            "status_label": donation.status.label,
            "description": donation.description,
            "expiry_note": donation.expiry_note,
            "donor": self.donor_party(donation.donor),
            "request_count": len(donation.requests),
            "pending_request_count": len(donation.pending_requests),
            "created_at": donation.created_at,
            "updated_at": donation.updated_at,
            "actions": self._donation_actions(donation),
        }

    def _sees_donor_contact(self, donation: FoodDonation) -> bool:
        if self._is_admin or self._owns(donation):
            return True
        return any(
            request.charity == self._viewer and request.status.holds_stock
            for request in donation.requests
        )

    def donation_detail(self, donation: FoodDonation) -> schemas.DonationDetailOut:
        full_view = self._is_admin or self._owns(donation)
        contact = self._sees_donor_contact(donation)
        if full_view:
            events = donation.timeline
            requests = [
                self.request(request)
                for request in sorted(donation.requests, key=lambda r: r.created_at, reverse=True)
            ]
        else:
            events = tuple(e for e in donation.timeline if e.action in self.CHARITY_VISIBLE_EVENTS)
            requests = []
        return schemas.DonationDetailOut(
            **self._donation_fields(donation),
            pickup_address=donation.pickup_address if contact else None,
            donor_contact=self._contact(donation.donor) if contact else None,
            requests=requests,
            timeline=self._timeline(reversed(events)),
        )

    def public_donation(self, donation: FoodDonation) -> schemas.PublicDonationOut:
        return schemas.PublicDonationOut(
            id=donation.id,
            food_name=donation.food_name,
            category_label=donation.category.label,
            available_label=donation.format_quantity(donation.available_quantity),
            donor_type_label=donation.donor.donor_type.label,
            city=donation.donor.contact.city,
            expiry_date=donation.expiry_date,
            days_until_expiry=donation.days_until_expiry(self._today),
            listed_at=donation.created_at,
        )

    # -------------------------------------------------------------- requests --

    def _request_actions(self, request: FoodRequest) -> schemas.RequestActionsOut:
        viewer = self._viewer
        if viewer is None or not viewer.can(Permission.REVIEW_REQUESTS):
            return schemas.RequestActionsOut()
        pending = request.status is RequestStatus.PENDING
        return schemas.RequestActionsOut(
            can_approve=pending,
            can_reject=pending,
            can_complete=request.status is RequestStatus.APPROVED,
        )

    def _request_fields(self, request: FoodRequest) -> dict[str, Any]:
        donation = request.donation
        snapshot = request.snapshot
        if donation is not None:
            donor = self.donor_party(donation.donor)
            brief: schemas.DonationBriefOut | None = schemas.DonationBriefOut(
                status=donation.status.value,
                status_label=donation.status.label,
                available_quantity=donation.available_quantity,
                expiry_date=donation.expiry_date,
                days_until_expiry=donation.days_until_expiry(self._today),
            )
        else:
            donor = schemas.PartyOut(
                id=snapshot.donor_id, name=snapshot.donor_name, city="", detail=""
            )
            brief = None
        return {
            "id": request.id,
            "donation_id": request.donation_id,
            "food_name": request.food_name,
            "category": request.category.value,
            "category_label": request.category.label,
            "unit": request.unit.value,
            "quantity": request.quantity,
            "quantity_label": request.format_quantity(),
            "note": request.note,
            "status": request.status.value,
            "status_label": request.status.label,
            "closed_automatically": request.closed_automatically,
            "decision_note": request.decision_note,
            "created_at": request.created_at,
            "decided_at": request.decided_at,
            "completed_at": request.completed_at,
            "charity": self.charity_party(request.charity),
            "donor": donor,
            "donation": brief,
            "actions": self._request_actions(request),
        }

    def request(self, request: FoodRequest) -> schemas.RequestOut:
        return schemas.RequestOut(**self._request_fields(request))

    def request_detail(self, request: FoodRequest) -> schemas.RequestDetailOut:
        viewer = self._viewer
        donation = request.donation
        confirmed = request.status.holds_stock
        is_admin = self._is_admin
        is_charity = viewer is not None and request.charity == viewer
        is_donor = viewer is not None and request.snapshot.donor_id == viewer.id
        show_donor = donation is not None and (is_admin or is_donor or (is_charity and confirmed))
        show_charity = is_admin or is_charity or (is_donor and confirmed)
        return schemas.RequestDetailOut(
            **self._request_fields(request),
            timeline=self._timeline(reversed(request.timeline)),
            pickup_address=donation.pickup_address if donation is not None and show_donor else None,
            donor_contact=self._contact(donation.donor)
            if donation is not None and show_donor
            else None,
            charity_contact=self._contact(request.charity) if show_charity else None,
        )

    def auto_closed(self, requests: Iterable[FoodRequest]) -> list[schemas.AutoClosedOut]:
        return [
            schemas.AutoClosedOut(
                id=request.id,
                charity_name=request.charity.name,
                quantity_label=request.format_quantity(),
                reason=request.decision_note,
            )
            for request in requests
        ]

    def request_outcome(self, outcome: Outcome[FoodRequest]) -> schemas.RequestActionResultOut:
        return schemas.RequestActionResultOut(
            request=self.request_detail(outcome.subject),
            auto_closed=self.auto_closed(outcome.auto_closed),
        )

    def donation_outcome(self, outcome: Outcome[FoodDonation]) -> schemas.DonationActionResultOut:
        return schemas.DonationActionResultOut(
            donation=self.donation_detail(outcome.subject),
            auto_closed=self.auto_closed(outcome.auto_closed),
        )

    # ------------------------------------------------------------ statistics --

    def overview(self, overview: Overview) -> schemas.OverviewOut:
        return schemas.OverviewOut(
            total_users=overview.total_users,
            total_donations=overview.total_donations,
            total_requests=overview.total_requests,
            users_by_role=self._counts(overview.users_by_role),
            donations_by_status=self._counts(overview.donations_by_status),
            requests_by_status=self._counts(overview.requests_by_status),
        )

    @staticmethod
    def unit_totals(totals: Iterable[UnitTotals]) -> list[schemas.UnitTotalsOut]:
        return [
            schemas.UnitTotalsOut(
                unit=item.unit.value,
                label=item.unit.label,
                listed=item.listed,
                allocated=item.allocated,
                delivered=item.delivered,
                available=item.available,
                expired=item.expired,
            )
            for item in totals
        ]

    @staticmethod
    def activity(items: Iterable[ActivityItem]) -> list[schemas.ActivityOut]:
        return [
            schemas.ActivityOut(
                at=item.at,
                action=item.action,
                message=item.message,
                subject_type=item.subject_type,
                subject_id=item.subject_id,
                subject_label=item.subject_label,
            )
            for item in items
        ]

    def dashboard(
        self, data: DonorDashboard | CharityDashboard | AdminDashboard
    ) -> schemas.DonorDashboardOut | schemas.CharityDashboardOut | schemas.AdminDashboardOut:
        if isinstance(data, DonorDashboard):
            return schemas.DonorDashboardOut(
                role="donor",
                total_donations=data.total_donations,
                active_donations=data.active_donations,
                pending_requests=data.pending_requests,
                awaiting_handover=data.awaiting_handover,
                completed_handovers=data.completed_handovers,
                status_counts=self._counts(data.status_counts),
                delivered=self._quantities(data.delivered),
                expiring_soon=[self.donation(d) for d in data.expiring_soon],
                recent_requests=[self.request(r) for r in data.recent_requests],
            )
        if isinstance(data, CharityDashboard):
            return schemas.CharityDashboardOut(
                role="charity",
                open_donations=data.open_donations,
                request_counts=self._counts(data.request_counts),
                received=self._quantities(data.received),
                recommended=[self.donation(d) for d in data.recommended],
                recent_requests=[self.request(r) for r in data.recent_requests],
            )
        return schemas.AdminDashboardOut(
            role="administrator",
            overview=self.overview(data.overview),
            awaiting_review=[self.request(r) for r in data.awaiting_review],
            awaiting_handover=[self.request(r) for r in data.awaiting_handover],
            expiring_soon=[self.donation(d) for d in data.expiring_soon],
            recent_activity=self.activity(data.recent_activity),
            unit_totals=self.unit_totals(data.unit_totals),
        )

    def _leaders(self, leaders: Iterable[Leader]) -> list[schemas.LeaderOut]:
        return [
            schemas.LeaderOut(
                user_id=leader.user_id,
                name=leader.name,
                city=leader.city,
                activity_count=leader.activity_count,
                handover_count=leader.handover_count,
                delivered=self._quantities(leader.delivered),
            )
            for leader in leaders
        ]

    def analytics(self, report: AnalyticsReport) -> schemas.AnalyticsOut:
        performance = report.performance
        return schemas.AnalyticsOut(
            generated_at=report.generated_at,
            overview=self.overview(report.overview),
            unit_totals=self.unit_totals(report.unit_totals),
            categories=[
                schemas.CategoryStatOut(
                    category=stat.category.value,
                    label=stat.category.label,
                    donations=stat.donations,
                    requests=stat.requests,
                    completed_requests=stat.completed_requests,
                )
                for stat in report.categories
            ],
            weekly=[
                schemas.WeeklyActivityOut(
                    week_start=week.week_start,
                    donations=week.donations,
                    requests=week.requests,
                    completed=week.completed,
                )
                for week in report.weekly
            ],
            performance=schemas.PerformanceOut(
                total=performance.total,
                pending=performance.pending,
                approved=performance.approved,
                completed=performance.completed,
                rejected_by_admin=performance.rejected_by_admin,
                closed_automatically=performance.closed_automatically,
                approval_rate=performance.approval_rate,
                average_decision_hours=performance.average_decision_hours,
                average_handover_hours=performance.average_handover_hours,
            ),
            top_donors=self._leaders(report.top_donors),
            top_charities=self._leaders(report.top_charities),
        )

    @staticmethod
    def impact(impact: PublicImpact) -> schemas.PublicImpactOut:
        return schemas.PublicImpactOut(
            meals_delivered=impact.meals_delivered,
            kilograms_delivered=impact.kilograms_delivered,
            litres_delivered=impact.litres_delivered,
            items_delivered=impact.items_delivered,
            handovers_completed=impact.handovers_completed,
            donations_listed=impact.donations_listed,
            open_donations=impact.open_donations,
            donors=impact.donors,
            charities=impact.charities,
            cities=impact.cities,
        )
