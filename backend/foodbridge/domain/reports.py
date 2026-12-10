"""ReportGenerator: statistics and dashboards computed from live domain objects.

Nothing here is stored or hard-coded: every number is calculated from the
users, donations and requests currently held by a :class:`DonationManager`.

Quantities are only ever added up *per unit* (meals with meals, kilograms with
kilograms). Adding "30 meals" to "12 kg" would produce a meaningless number.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from enum import Enum
from typing import ClassVar, TypeVar

from foodbridge.domain.donation import FoodDonation
from foodbridge.domain.enums import DonationStatus, FoodCategory, FoodUnit, RequestStatus, Role
from foodbridge.domain.exceptions import ValidationError
from foodbridge.domain.manager import DonationManager
from foodbridge.domain.request import FoodRequest
from foodbridge.domain.users import Charity, Donor, User

E = TypeVar("E", bound=Enum)
Item = TypeVar("Item")


# ------------------------------------------------------------ report shapes --


@dataclass(frozen=True, slots=True)
class UnitTotals:
    """How much food, in one unit, has moved through each stage."""

    unit: FoodUnit
    listed: int = 0
    allocated: int = 0
    delivered: int = 0
    available: int = 0
    expired: int = 0


@dataclass(frozen=True, slots=True)
class CategoryStat:
    category: FoodCategory
    donations: int
    requests: int
    completed_requests: int


@dataclass(frozen=True, slots=True)
class WeeklyActivity:
    week_start: date
    donations: int
    requests: int
    completed: int


@dataclass(frozen=True, slots=True)
class RequestPerformance:
    total: int
    pending: int
    approved: int
    completed: int
    rejected_by_admin: int
    closed_automatically: int
    approval_rate: float | None
    average_decision_hours: float | None
    average_handover_hours: float | None


@dataclass(frozen=True, slots=True)
class Leader:
    """A row in a leaderboard (top donors or top charities).

    ``activity_count`` is the number of donations listed (donors) or requests made
    (charities); ``handover_count`` is the number of completed handovers. Rows are
    ranked by handovers first, then by activity.
    """

    user_id: str
    name: str
    city: str
    activity_count: int
    handover_count: int
    delivered: dict[FoodUnit, int] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Overview:
    users_by_role: dict[Role, int]
    donations_by_status: dict[DonationStatus, int]
    requests_by_status: dict[RequestStatus, int]

    @property
    def total_users(self) -> int:
        return sum(self.users_by_role.values())

    @property
    def total_donations(self) -> int:
        return sum(self.donations_by_status.values())

    @property
    def total_requests(self) -> int:
        return sum(self.requests_by_status.values())


@dataclass(frozen=True, slots=True)
class ActivityItem:
    at: datetime
    action: str
    message: str
    subject_type: str
    subject_id: str
    subject_label: str


@dataclass(frozen=True, slots=True)
class DonorDashboard:
    donor: Donor
    status_counts: dict[DonationStatus, int]
    total_donations: int
    active_donations: int
    pending_requests: int
    awaiting_handover: int
    completed_handovers: int
    delivered: dict[FoodUnit, int]
    expiring_soon: list[FoodDonation]
    recent_requests: list[FoodRequest]
    role: Role = Role.DONOR


@dataclass(frozen=True, slots=True)
class CharityDashboard:
    charity: Charity
    request_counts: dict[RequestStatus, int]
    received: dict[FoodUnit, int]
    open_donations: int
    recommended: list[FoodDonation]
    recent_requests: list[FoodRequest]
    role: Role = Role.CHARITY


@dataclass(frozen=True, slots=True)
class AdminDashboard:
    overview: Overview
    awaiting_review: list[FoodRequest]
    awaiting_handover: list[FoodRequest]
    expiring_soon: list[FoodDonation]
    recent_activity: list[ActivityItem]
    unit_totals: list[UnitTotals]
    role: Role = Role.ADMINISTRATOR


@dataclass(frozen=True, slots=True)
class AnalyticsReport:
    generated_at: datetime
    overview: Overview
    unit_totals: list[UnitTotals]
    categories: list[CategoryStat]
    weekly: list[WeeklyActivity]
    performance: RequestPerformance
    top_donors: list[Leader]
    top_charities: list[Leader]


@dataclass(frozen=True, slots=True)
class PublicImpact:
    """Headline numbers shown on the public landing page."""

    meals_delivered: int
    kilograms_delivered: int
    litres_delivered: int
    items_delivered: int
    handovers_completed: int
    donations_listed: int
    open_donations: int
    donors: int
    charities: int
    cities: int


# ---------------------------------------------------------------- generator --


class ReportGenerator:
    """Builds read-only statistics from a DonationManager (aggregation, not ownership)."""

    EXPIRING_SOON_DAYS: ClassVar[int] = 3
    TREND_WEEKS: ClassVar[int] = 8
    LEADERBOARD_SIZE: ClassVar[int] = 5
    EXPORT_DATASETS: ClassVar[tuple[str, ...]] = ("donations", "requests", "users")
    _ACTIVITY_DONATION_ACTIONS: ClassVar[frozenset[str]] = frozenset(
        {"created", "updated", "marked_expired", "status_changed"}
    )

    def __init__(self, manager: DonationManager) -> None:
        self._manager = manager

    # ---------------------------------------------------------- utilities --

    @staticmethod
    def _count_by(
        items: Iterable[Item], enum_cls: type[E], key: Callable[[Item], E]
    ) -> dict[E, int]:
        counts = dict.fromkeys(enum_cls, 0)
        for item in items:
            counts[key(item)] += 1
        return counts

    @staticmethod
    def _sum_by_unit(requests: Iterable[FoodRequest]) -> dict[FoodUnit, int]:
        totals: dict[FoodUnit, int] = {}
        for request in requests:
            totals[request.unit] = totals.get(request.unit, 0) + request.quantity
        return totals

    @staticmethod
    def _average(values: list[float]) -> float | None:
        return round(sum(values) / len(values), 1) if values else None

    # ------------------------------------------------------------ building blocks --

    def overview(self) -> Overview:
        return Overview(
            users_by_role=self._count_by(self._manager.all_users, Role, lambda user: user.role),
            donations_by_status=self._count_by(
                self._manager.all_donations, DonationStatus, lambda donation: donation.status
            ),
            requests_by_status=self._count_by(
                self._manager.all_requests, RequestStatus, lambda request: request.status
            ),
        )

    def unit_totals(self, donations: Iterable[FoodDonation] | None = None) -> list[UnitTotals]:
        pool = list(self._manager.all_donations if donations is None else donations)
        today = self._manager.today()
        rows: list[UnitTotals] = []
        for unit in FoodUnit:
            group = [donation for donation in pool if donation.unit is unit]
            if not group:
                continue
            rows.append(
                UnitTotals(
                    unit=unit,
                    listed=sum(d.quantity for d in group),
                    allocated=sum(d.allocated_quantity for d in group),
                    delivered=sum(d.delivered_quantity for d in group),
                    available=sum(d.available_quantity for d in group if d.accepts_requests(today)),
                    expired=sum(
                        d.available_quantity for d in group if d.status is DonationStatus.EXPIRED
                    ),
                )
            )
        return rows

    def expiring_soon(
        self, days: int | None = None, donations: Iterable[FoodDonation] | None = None
    ) -> list[FoodDonation]:
        """Open donations that expire within ``days`` (default ``EXPIRING_SOON_DAYS``)."""
        today = self._manager.today()
        limit = self.EXPIRING_SOON_DAYS if days is None else days
        pool = self._manager.all_donations if donations is None else donations
        candidates = [
            donation
            for donation in pool
            if donation.accepts_requests(today) and 0 <= donation.days_until_expiry(today) <= limit
        ]
        return sorted(candidates, key=lambda d: (d.expiry_date, -d.available_quantity))

    def category_breakdown(self) -> list[CategoryStat]:
        donations = self._manager.all_donations
        requests = self._manager.all_requests
        stats = [
            CategoryStat(
                category=category,
                donations=sum(1 for d in donations if d.category is category),
                requests=sum(1 for r in requests if r.category is category),
                completed_requests=sum(
                    1
                    for r in requests
                    if r.category is category and r.status is RequestStatus.COMPLETED
                ),
            )
            for category in FoodCategory
        ]
        return sorted(
            stats, key=lambda stat: (-stat.donations, -stat.requests, stat.category.label)
        )

    def weekly_activity(self, weeks: int | None = None) -> list[WeeklyActivity]:
        """Donations listed, requests submitted and handovers completed per week (Mon–Sun)."""
        count = self.TREND_WEEKS if weeks is None else weeks
        if count < 1:
            raise ValidationError("At least one week is required.", field="weeks")
        clock = self._manager.clock
        today = clock.today()
        current_week = today - timedelta(days=today.weekday())
        starts = [current_week - timedelta(weeks=offset) for offset in range(count - 1, -1, -1)]

        def week_of(moment: datetime) -> date:
            local_day = moment.astimezone(clock.timezone).date()
            return local_day - timedelta(days=local_day.weekday())

        requests = self._manager.all_requests
        listed = Counter(week_of(d.created_at) for d in self._manager.all_donations)
        submitted = Counter(week_of(r.created_at) for r in requests)
        completed = Counter(week_of(r.completed_at) for r in requests if r.completed_at)
        return [
            WeeklyActivity(start, listed[start], submitted[start], completed[start])
            for start in starts
        ]

    def request_performance(self) -> RequestPerformance:
        requests = self._manager.all_requests
        by_status = self._count_by(requests, RequestStatus, lambda r: r.status)
        auto_closed = sum(1 for r in requests if r.closed_automatically)
        rejected_by_admin = by_status[RequestStatus.REJECTED] - auto_closed
        positive = by_status[RequestStatus.APPROVED] + by_status[RequestStatus.COMPLETED]
        decided = positive + rejected_by_admin
        decision_hours = [
            (r.decided_at - r.created_at).total_seconds() / 3600
            for r in requests
            if r.decided_at is not None and r.decided_by_id is not None
        ]
        handover_hours = [
            (r.completed_at - r.decided_at).total_seconds() / 3600
            for r in requests
            if r.completed_at is not None and r.decided_at is not None
        ]
        return RequestPerformance(
            total=len(requests),
            pending=by_status[RequestStatus.PENDING],
            approved=by_status[RequestStatus.APPROVED],
            completed=by_status[RequestStatus.COMPLETED],
            rejected_by_admin=rejected_by_admin,
            closed_automatically=auto_closed,
            approval_rate=round(positive / decided, 3) if decided else None,
            average_decision_hours=self._average(decision_hours),
            average_handover_hours=self._average(handover_hours),
        )

    def top_donors(self, limit: int | None = None) -> list[Leader]:
        size = self.LEADERBOARD_SIZE if limit is None else limit
        leaders = []
        for donor in self._manager.users(Role.DONOR):
            donations = self._manager.find_donations(donor=donor)
            if not donations:
                continue
            handovers = [
                r for d in donations for r in d.requests if r.status is RequestStatus.COMPLETED
            ]
            leaders.append(
                Leader(
                    user_id=donor.id,
                    name=donor.name,
                    city=donor.contact.city,
                    activity_count=len(donations),
                    handover_count=len(handovers),
                    delivered=self._sum_by_unit(handovers),
                )
            )
        return self._rank(leaders)[:size]

    def top_charities(self, limit: int | None = None) -> list[Leader]:
        size = self.LEADERBOARD_SIZE if limit is None else limit
        leaders = []
        for charity in self._manager.users(Role.CHARITY):
            requests = self._manager.find_requests(charity=charity)
            if not requests:
                continue
            received = [r for r in requests if r.status is RequestStatus.COMPLETED]
            leaders.append(
                Leader(
                    user_id=charity.id,
                    name=charity.name,
                    city=charity.contact.city,
                    activity_count=len(requests),
                    handover_count=len(received),
                    delivered=self._sum_by_unit(received),
                )
            )
        return self._rank(leaders)[:size]

    @staticmethod
    def _rank(leaders: list[Leader]) -> list[Leader]:
        """Most handovers first, then most activity, then alphabetical."""
        return sorted(leaders, key=lambda row: (-row.handover_count, -row.activity_count, row.name))

    def recent_activity(self, limit: int = 8) -> list[ActivityItem]:
        items = [
            ActivityItem(event.at, event.action, event.message, "donation", d.id, d.food_name)
            for d in self._manager.all_donations
            for event in d.timeline
            if event.action in self._ACTIVITY_DONATION_ACTIONS
        ]
        items += [
            ActivityItem(event.at, event.action, event.message, "request", r.id, r.food_name)
            for r in self._manager.all_requests
            for event in r.timeline
        ]
        items.sort(key=lambda item: item.at, reverse=True)
        return items[:limit]

    # ----------------------------------------------------------------- dashboards --

    def donor_dashboard(self, donor: Donor) -> DonorDashboard:
        donations = self._manager.find_donations(donor=donor)
        incoming = self._manager.find_requests(donor=donor)
        return DonorDashboard(
            donor=donor,
            status_counts=self._count_by(donations, DonationStatus, lambda d: d.status),
            total_donations=len(donations),
            active_donations=sum(1 for d in donations if not d.status.is_closed),
            pending_requests=sum(1 for r in incoming if r.status is RequestStatus.PENDING),
            awaiting_handover=sum(1 for r in incoming if r.status is RequestStatus.APPROVED),
            completed_handovers=sum(1 for r in incoming if r.status is RequestStatus.COMPLETED),
            delivered=self._sum_by_unit(r for r in incoming if r.status is RequestStatus.COMPLETED),
            expiring_soon=self.expiring_soon(donations=donations),
            recent_requests=incoming[:5],
        )

    def charity_dashboard(self, charity: Charity) -> CharityDashboard:
        mine = self._manager.find_requests(charity=charity)
        open_donations = self._manager.browse_donations(sort="expiry")
        already_pending = {r.donation_id for r in mine if r.status is RequestStatus.PENDING}
        return CharityDashboard(
            charity=charity,
            request_counts=self._count_by(mine, RequestStatus, lambda r: r.status),
            received=self._sum_by_unit(r for r in mine if r.status is RequestStatus.COMPLETED),
            open_donations=len(open_donations),
            recommended=[d for d in open_donations if d.id not in already_pending][:4],
            recent_requests=mine[:5],
        )

    def admin_dashboard(self) -> AdminDashboard:
        pending = sorted(
            self._manager.find_requests(RequestStatus.PENDING), key=lambda r: r.created_at
        )
        approved = sorted(
            self._manager.find_requests(RequestStatus.APPROVED),
            key=lambda r: r.decided_at or r.created_at,
        )
        return AdminDashboard(
            overview=self.overview(),
            awaiting_review=pending[:6],
            awaiting_handover=approved[:6],
            expiring_soon=self.expiring_soon()[:6],
            recent_activity=self.recent_activity(),
            unit_totals=self.unit_totals(),
        )

    def dashboard_for(self, user: User) -> DonorDashboard | CharityDashboard | AdminDashboard:
        """Polymorphic dispatch: each user class decides which dashboard it gets."""
        dashboard: DonorDashboard | CharityDashboard | AdminDashboard = user.build_dashboard(self)
        return dashboard

    # -------------------------------------------------------------- full reports --

    def analytics(self) -> AnalyticsReport:
        return AnalyticsReport(
            generated_at=self._manager.now(),
            overview=self.overview(),
            unit_totals=self.unit_totals(),
            categories=self.category_breakdown(),
            weekly=self.weekly_activity(),
            performance=self.request_performance(),
            top_donors=self.top_donors(),
            top_charities=self.top_charities(),
        )

    def public_impact(self) -> PublicImpact:
        completed = [r for r in self._manager.all_requests if r.status is RequestStatus.COMPLETED]
        delivered = self._sum_by_unit(completed)
        users = self._manager.all_users
        cities = {
            u.contact.city.casefold() for u in users if u.contact.city
        }  # a set removes repeats
        return PublicImpact(
            meals_delivered=delivered.get(FoodUnit.MEALS, 0),
            kilograms_delivered=delivered.get(FoodUnit.KILOGRAMS, 0),
            litres_delivered=delivered.get(FoodUnit.LITRES, 0),
            items_delivered=delivered.get(FoodUnit.ITEMS, 0),
            handovers_completed=len(completed),
            donations_listed=len(self._manager.all_donations),
            open_donations=len(self._manager.browse_donations()),
            donors=sum(1 for u in users if u.role is Role.DONOR),
            charities=sum(1 for u in users if u.role is Role.CHARITY),
            cities=len(cities),
        )

    def export_table(self, dataset: str) -> tuple[list[str], list[list[str]]]:
        """Rows for CSV export: ``("donations" | "requests" | "users") -> (headers, rows)``."""
        if dataset == "donations":
            return self._donation_table()
        if dataset == "requests":
            return self._request_table()
        if dataset == "users":
            return self._user_table()
        allowed = ", ".join(self.EXPORT_DATASETS)
        raise ValidationError(
            f"Unknown dataset '{dataset}'. Choose one of: {allowed}.", field="dataset"
        )

    def _donation_table(self) -> tuple[list[str], list[list[str]]]:
        headers = [
            "Donation ID", "Food", "Category", "Unit", "Quantity", "Allocated", "Delivered",
            "Available", "Status", "Donation date", "Expiry date", "Donor", "City", "Listed at",
        ]  # fmt: skip
        rows = [
            [
                d.id,
                d.food_name,
                d.category.label,
                d.unit.value,
                str(d.quantity),
                str(d.allocated_quantity),
                str(d.delivered_quantity),
                str(d.available_quantity),
                d.status.label,
                d.donation_date.isoformat(),
                d.expiry_date.isoformat(),
                d.donor.name,
                d.donor.contact.city,
                d.created_at.isoformat(timespec="minutes"),
            ]
            for d in self._manager.find_donations(sort="newest")
        ]
        return headers, rows

    def _request_table(self) -> tuple[list[str], list[list[str]]]:
        headers = [
            "Request ID", "Donation ID", "Food", "Category", "Quantity", "Unit", "Status",
            "Charity", "Donor", "Requested at", "Decided at", "Completed at", "Decision note",
        ]  # fmt: skip
        rows = [
            [
                r.id,
                r.donation_id,
                r.food_name,
                r.category.label,
                str(r.quantity),
                r.unit.value,
                r.status.label,
                r.charity.name,
                r.snapshot.donor_name,
                r.created_at.isoformat(timespec="minutes"),
                r.decided_at.isoformat(timespec="minutes") if r.decided_at else "",
                r.completed_at.isoformat(timespec="minutes") if r.completed_at else "",
                r.decision_note,
            ]
            for r in self._manager.find_requests()
        ]
        return headers, rows

    def _user_table(self) -> tuple[list[str], list[list[str]]]:
        headers = ["User ID", "Role", "Name", "Email", "Phone", "City", "Profile", "Joined"]
        rows = []
        for user in self._manager.users():
            if isinstance(user, Donor):
                profile = user.donor_type.label
            elif isinstance(user, Charity):
                profile = f"Reg. {user.registration_number}"
            else:
                profile = "Administrator"
            rows.append(
                [
                    user.id,
                    user.role.label,
                    user.name,
                    user.email,
                    user.contact.phone,
                    user.contact.city,
                    profile,
                    user.created_at.date().isoformat(),
                ]
            )
        return headers, rows
