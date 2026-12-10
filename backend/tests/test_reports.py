"""ReportGenerator: statistics are computed from live data, per unit, never invented."""

from __future__ import annotations

from datetime import timedelta

import pytest

from foodbridge.domain import (
    DonationManager,
    DonationStatus,
    FoodUnit,
    ReportGenerator,
    RequestStatus,
    Role,
    ValidationError,
)
from foodbridge.domain.clock import FixedClock
from foodbridge.domain.reports import AdminDashboard, CharityDashboard, DonorDashboard
from tests.conftest import Factory


@pytest.fixture
def scenario(make: Factory, manager: DonationManager, clock: FixedClock) -> dict[str, object]:
    """Two donors, two charities, meals and kilograms, every request outcome."""
    admin = make.admin()
    donor_a = make.donor(name="Alpha Banquets", city="Lahore")
    donor_b = make.donor(name="Beta Grocers", city="Karachi")
    charity_a = make.charity(name="Hope Kitchen", city="Lahore")
    charity_b = make.charity(name="Star Home", city="Islamabad")

    pulao = make.donation(donor_a, quantity=30)
    rice = make.donation(
        donor_b, food_name="Rice", category="grains_pulses", unit="kg", quantity=50
    )
    make.donation(donor_b, food_name="Milk", category="dairy_eggs", unit="litres", quantity=8)

    done = make.request(pulao, charity_a, quantity=10)
    clock.advance(hours=1)
    approved = make.request(pulao, charity_b, quantity=15)
    clock.advance(hours=1)
    rejected = make.request(rice, charity_a, quantity=20)
    pending = make.request(rice, charity_b, quantity=5)

    clock.advance(hours=2)
    manager.approve_request(admin, done.id)
    manager.approve_request(admin, approved.id)
    manager.reject_request(admin, rejected.id, "Pickup time does not work")
    clock.advance(hours=6)
    manager.complete_request(admin, done.id)
    return {
        "admin": admin,
        "donor_a": donor_a,
        "charity_a": charity_a,
        "pulao": pulao,
        "pending": pending,
    }


class TestOverview:
    def test_counts_by_role_and_status(
        self, manager: DonationManager, scenario: dict[str, object]
    ) -> None:
        overview = ReportGenerator(manager).overview()
        assert overview.users_by_role == {Role.DONOR: 2, Role.CHARITY: 2, Role.ADMINISTRATOR: 1}
        assert overview.total_users == 5
        assert overview.donations_by_status[DonationStatus.PARTIALLY_REQUESTED] == 1
        assert overview.donations_by_status[DonationStatus.AVAILABLE] == 2
        assert overview.requests_by_status == {
            RequestStatus.PENDING: 1,
            RequestStatus.APPROVED: 1,
            RequestStatus.REJECTED: 1,
            RequestStatus.COMPLETED: 1,
        }

    def test_quantities_are_only_summed_within_a_unit(
        self, manager: DonationManager, scenario: dict[str, object]
    ) -> None:
        totals = {row.unit: row for row in ReportGenerator(manager).unit_totals()}
        assert set(totals) == {FoodUnit.MEALS, FoodUnit.KILOGRAMS, FoodUnit.LITRES}
        meals = totals[FoodUnit.MEALS]
        assert (meals.listed, meals.allocated, meals.delivered, meals.available) == (30, 25, 10, 5)
        assert totals[FoodUnit.KILOGRAMS].allocated == 0  # rejected/pending hold nothing

    def test_request_performance(
        self, manager: DonationManager, scenario: dict[str, object]
    ) -> None:
        performance = ReportGenerator(manager).request_performance()
        assert performance.total == 4
        assert performance.rejected_by_admin == 1
        assert performance.closed_automatically == 0
        assert performance.approval_rate == pytest.approx(2 / 3, abs=0.001)
        assert performance.average_handover_hours == pytest.approx(6.0)

    def test_empty_platform_has_no_rates(self, manager: DonationManager) -> None:
        performance = ReportGenerator(manager).request_performance()
        assert performance.total == 0
        assert performance.approval_rate is None
        assert performance.average_decision_hours is None


class TestDashboards:
    def test_each_role_gets_its_own_dashboard(
        self, make: Factory, manager: DonationManager, scenario: dict[str, object]
    ) -> None:
        reports = ReportGenerator(manager)
        assert isinstance(reports.dashboard_for(scenario["donor_a"]), DonorDashboard)  # type: ignore[arg-type]
        assert isinstance(reports.dashboard_for(scenario["charity_a"]), CharityDashboard)  # type: ignore[arg-type]
        assert isinstance(reports.dashboard_for(scenario["admin"]), AdminDashboard)  # type: ignore[arg-type]

    def test_donor_dashboard_figures(
        self, manager: DonationManager, scenario: dict[str, object]
    ) -> None:
        dashboard = ReportGenerator(manager).dashboard_for(scenario["donor_a"])  # type: ignore[arg-type]
        assert isinstance(dashboard, DonorDashboard)
        assert dashboard.total_donations == 1
        assert dashboard.awaiting_handover == 1
        assert dashboard.completed_handovers == 1
        assert dashboard.delivered == {FoodUnit.MEALS: 10}

    def test_charity_dashboard_figures(
        self, manager: DonationManager, scenario: dict[str, object]
    ) -> None:
        dashboard = ReportGenerator(manager).dashboard_for(scenario["charity_a"])  # type: ignore[arg-type]
        assert isinstance(dashboard, CharityDashboard)
        assert dashboard.request_counts[RequestStatus.COMPLETED] == 1
        assert dashboard.request_counts[RequestStatus.REJECTED] == 1
        assert dashboard.received == {FoodUnit.MEALS: 10}
        assert dashboard.open_donations == 3

    def test_admin_dashboard_lists_work_to_do(
        self, manager: DonationManager, scenario: dict[str, object]
    ) -> None:
        dashboard = ReportGenerator(manager).admin_dashboard()
        assert dashboard.awaiting_review == [scenario["pending"]]
        assert [r.status for r in dashboard.awaiting_handover] == [RequestStatus.APPROVED]
        assert dashboard.recent_activity[0].at >= dashboard.recent_activity[-1].at


class TestTrendsAndLeaders:
    def test_weekly_activity_covers_eight_weeks(
        self, manager: DonationManager, clock: FixedClock, scenario: dict[str, object]
    ) -> None:
        weeks = ReportGenerator(manager).weekly_activity()
        assert len(weeks) == ReportGenerator.TREND_WEEKS
        assert weeks[-1].week_start.weekday() == 0
        assert weeks[-1].week_start <= clock.today()
        assert sum(week.donations for week in weeks) == 3
        assert sum(week.requests for week in weeks) == 4
        assert sum(week.completed for week in weeks) == 1

    def test_weekly_activity_needs_at_least_one_week(self, manager: DonationManager) -> None:
        with pytest.raises(ValidationError):
            ReportGenerator(manager).weekly_activity(weeks=0)

    def test_leaders_rank_by_completed_handovers(
        self, manager: DonationManager, scenario: dict[str, object]
    ) -> None:
        reports = ReportGenerator(manager)
        donors = reports.top_donors()
        assert donors[0].name == "Alpha Banquets"
        assert donors[0].handover_count == 1
        assert donors[0].delivered == {FoodUnit.MEALS: 10}
        charities = reports.top_charities()
        assert charities[0].name == "Hope Kitchen"
        assert charities[0].activity_count == 2

    def test_category_breakdown_covers_every_category(
        self, manager: DonationManager, scenario: dict[str, object]
    ) -> None:
        stats = ReportGenerator(manager).category_breakdown()
        assert len(stats) == 8
        assert stats[0].donations >= stats[-1].donations

    def test_expiring_soon(
        self, make: Factory, manager: DonationManager, scenario: dict[str, object]
    ) -> None:
        far = make.donation(expiry_date=manager.today() + timedelta(days=10))
        soon = ReportGenerator(manager).expiring_soon()
        assert scenario["pulao"] in soon
        assert far not in soon


class TestPublicFiguresAndExports:
    def test_public_impact(self, manager: DonationManager, scenario: dict[str, object]) -> None:
        impact = ReportGenerator(manager).public_impact()
        assert impact.meals_delivered == 10
        assert impact.kilograms_delivered == 0
        assert impact.handovers_completed == 1
        assert impact.donations_listed == 3
        assert impact.donors == 2
        assert impact.charities == 2
        assert impact.cities == 3

    @pytest.mark.parametrize(("dataset", "rows"), [("donations", 3), ("requests", 4), ("users", 5)])
    def test_export_tables(
        self, manager: DonationManager, scenario: dict[str, object], dataset: str, rows: int
    ) -> None:
        headers, table = ReportGenerator(manager).export_table(dataset)
        assert len(table) == rows
        assert all(len(row) == len(headers) for row in table)
        assert all(isinstance(cell, str) for row in table for cell in row)

    def test_export_never_contains_password_hashes(
        self, manager: DonationManager, scenario: dict[str, object]
    ) -> None:
        _, table = ReportGenerator(manager).export_table("users")
        assert not any("pbkdf2" in cell for row in table for cell in row)

    def test_unknown_dataset(self, manager: DonationManager) -> None:
        with pytest.raises(ValidationError):
            ReportGenerator(manager).export_table("passwords")
