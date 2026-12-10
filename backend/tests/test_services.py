"""Service layer, composition root (container) and the demo-data seeder."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from foodbridge.config import Settings
from foodbridge.container import ServiceContainer
from foodbridge.domain import (
    AuthenticationError,
    DonationStatus,
    PermissionDeniedError,
    RequestStatus,
    Role,
    ValidationError,
)
from foodbridge.domain.clock import FixedClock
from foodbridge.domain.exceptions import ConfigurationError, TooManyAttemptsError
from foodbridge.domain.reports import AdminDashboard, CharityDashboard, DonorDashboard
from foodbridge.seed import DemoSeeder
from foodbridge.storage import MemoryStorage
from tests.conftest import PASSWORD


def donation_fields(clock: FixedClock, **overrides: Any) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "food_name": "Vegetable Pulao",
        "category": "prepared_meals",
        "unit": "meals",
        "quantity": 30,
        "donation_date": clock.today(),
        "expiry_date": clock.today() + timedelta(days=2),
    }
    fields.update(overrides)
    return fields


def register(container: ServiceContainer, role: str, email: str, **extra: str) -> str:
    profile = {"donor": {"donor_type": "bakery"}, "charity": {"registration_number": "PK-9999"}}
    result = container.auth.register(
        role=role,
        name=f"{role.title()} Account",
        email=email,
        password=PASSWORD,
        phone="+92 300 1234567",
        city="Lahore",
        **(profile.get(role, {}) | extra),
    )
    return result.user.id


@pytest.fixture
def people(container: ServiceContainer) -> dict[str, str]:
    admin = container.auth.create_administrator(
        name="Site Admin", email="admin@example.com", password=PASSWORD
    )
    return {
        "admin": admin.id,
        "donor": register(container, "donor", "donor@example.com"),
        "other_donor": register(container, "donor", "other@example.com"),
        "charity": register(container, "charity", "charity@example.org"),
    }


class TestAuthService:
    def test_register_then_sign_in(self, container: ServiceContainer) -> None:
        result = container.auth.register(
            role="charity",
            name="Hope Kitchen",
            email="Hope@Example.org",
            password=PASSWORD,
            phone="+92 300 1234567",
            city="Lahore",
            registration_number="PK-1234",
        )
        assert result.token
        login = container.auth.login("hope@example.org", PASSWORD)
        assert container.auth.resolve_session(login.token) == result.user

    def test_password_change_ends_older_sessions(
        self, container: ServiceContainer, people: dict[str, str]
    ) -> None:
        old = container.auth.login("donor@example.com", PASSWORD).token
        fresh = container.auth.change_password(people["donor"], PASSWORD, "Changed123").token
        with pytest.raises(AuthenticationError, match="ended"):
            container.auth.resolve_session(old)
        assert container.auth.resolve_session(fresh).id == people["donor"]
        container.auth.login("donor@example.com", "Changed123")

    def test_sessions_of_deleted_accounts_are_refused(self, container: ServiceContainer) -> None:
        token = container.auth.register(
            role="donor",
            name="Short Lived",
            email="gone@example.com",
            password=PASSWORD,
            phone="+92 300 1234567",
            city="Lahore",
        ).token
        with container.storage.session() as session:
            snapshot = session.load()
            snapshot["users"] = []
            session.save(snapshot)
        with pytest.raises(AuthenticationError, match="no longer exists"):
            container.auth.resolve_session(token)

    def test_repeated_failures_are_throttled(
        self, container: ServiceContainer, people: dict[str, str]
    ) -> None:
        for _ in range(8):
            with pytest.raises(AuthenticationError):
                container.auth.login("donor@example.com", "Wrong1234")
        with pytest.raises(TooManyAttemptsError):
            container.auth.login("donor@example.com", PASSWORD)

    def test_profile_update(self, container: ServiceContainer, people: dict[str, str]) -> None:
        user = container.auth.update_profile(people["charity"], city="Karachi")
        assert user.contact.city == "Karachi"
        with pytest.raises(ValidationError):
            container.auth.update_profile(people["charity"], name="")

    def test_configured_administrator_is_created_once(self, container: ServiceContainer) -> None:
        details = {"name": "Root", "email": "root@example.com", "password": PASSWORD}
        assert container.auth.ensure_administrator(**details) is not None
        assert container.auth.ensure_administrator(**details) is None

    def test_configured_admin_email_cannot_belong_to_a_donor(
        self, container: ServiceContainer, people: dict[str, str]
    ) -> None:
        with pytest.raises(ConfigurationError):
            container.auth.ensure_administrator(
                name="X", email="donor@example.com", password=PASSWORD
            )


class TestRoleServices:
    def test_donor_lists_are_scoped(
        self, container: ServiceContainer, clock: FixedClock, people: dict[str, str]
    ) -> None:
        donors = container.donors
        active = donors.create_donation(people["donor"], **donation_fields(clock))
        expired = donors.create_donation(
            people["donor"], **donation_fields(clock, food_name="Bread", expiry_date=clock.today())
        )
        donors.create_donation(people["other_donor"], **donation_fields(clock))
        clock.advance(days=1)
        assert [d.id for d in donors.list_donations(people["donor"], scope="active")] == [active.id]
        assert [d.id for d in donors.list_donations(people["donor"], scope="history")] == [
            expired.id
        ]
        assert len(donors.list_donations(people["donor"])) == 2
        assert donors.list_donations(people["donor"], status="expired")[0].id == expired.id
        with pytest.raises(ValidationError):
            donors.list_donations(people["donor"], scope="someday")

    def test_donors_only_see_their_own_donations(
        self, container: ServiceContainer, clock: FixedClock, people: dict[str, str]
    ) -> None:
        donation = container.donors.create_donation(people["donor"], **donation_fields(clock))
        with pytest.raises(PermissionDeniedError):
            container.donors.get_donation(people["other_donor"], donation.id)

    def test_services_check_the_account_type(
        self, container: ServiceContainer, clock: FixedClock, people: dict[str, str]
    ) -> None:
        with pytest.raises(PermissionDeniedError, match="donor account"):
            container.donors.create_donation(people["charity"], **donation_fields(clock))
        with pytest.raises(PermissionDeniedError, match="charity account"):
            container.charities.browse(people["donor"])
        with pytest.raises(PermissionDeniedError, match="administrator account"):
            container.admin.list_users(people["donor"])

    def test_full_workflow_through_the_services(
        self, container: ServiceContainer, clock: FixedClock, people: dict[str, str]
    ) -> None:
        donation = container.donors.create_donation(people["donor"], **donation_fields(clock))
        request = container.charities.submit_request(people["charity"], donation.id, 10, "Dinner")
        view = container.charities.view_donation(people["charity"], donation.id)
        assert view.can_request is False  # one pending request at a time
        assert [r.id for r in view.my_requests] == [request.id]

        incoming = container.donors.incoming_requests(people["donor"])
        assert [r.id for r in incoming] == [request.id]

        container.admin.approve_request(people["admin"], request.id)
        container.admin.complete_request(people["admin"], request.id)
        history = container.charities.list_requests(people["charity"], scope="history")
        assert [r.status for r in history] == [RequestStatus.COMPLETED]
        detail = container.donors.get_donation(people["donor"], donation.id)
        assert detail.delivered_quantity == 10
        assert detail.status is DonationStatus.PARTIALLY_REQUESTED

    def test_admin_sees_a_users_activity(
        self, container: ServiceContainer, clock: FixedClock, people: dict[str, str]
    ) -> None:
        donation = container.donors.create_donation(people["donor"], **donation_fields(clock))
        container.charities.submit_request(people["charity"], donation.id, 4)
        donor_activity = container.admin.get_user(people["admin"], people["donor"])
        charity_activity = container.admin.get_user(people["admin"], people["charity"])
        assert len(donor_activity.donations) == 1
        assert len(donor_activity.requests) == 1
        assert len(charity_activity.requests) == 1
        assert charity_activity.donations == []
        users = container.admin.list_users(people["admin"], role="donor")
        assert {u.role for u in users} == {Role.DONOR}

    def test_dashboards_are_chosen_by_role(
        self, container: ServiceContainer, people: dict[str, str]
    ) -> None:
        insights = container.insights
        assert isinstance(insights.dashboard(people["donor"]), DonorDashboard)
        assert isinstance(insights.dashboard(people["charity"]), CharityDashboard)
        assert isinstance(insights.dashboard(people["admin"]), AdminDashboard)


class TestContainerBootstrap:
    def test_demo_mode_seeds_an_empty_store_once(
        self, settings: Settings, clock: FixedClock
    ) -> None:
        storage = MemoryStorage()
        container = ServiceContainer(
            replace(settings, demo_mode=True), storage=storage, clock=clock
        )
        container.bootstrap()
        saves = storage.saves
        container.bootstrap()  # idempotent
        assert storage.saves == saves
        with container.uow.read() as manager:
            assert len(manager.all_donations) == 20
            assert manager.integrity_problems() == []

    def test_without_demo_mode_nothing_is_seeded(self, container: ServiceContainer) -> None:
        container.bootstrap()
        assert container.storage.is_empty()

    def test_environment_administrator_is_created(
        self, settings: Settings, clock: FixedClock
    ) -> None:
        configured = replace(
            settings, admin_email="ops@example.com", admin_password="OpsPass123", admin_name="Ops"
        )
        container = ServiceContainer(configured, storage=MemoryStorage(), clock=clock)
        container.bootstrap()
        assert container.auth.login("ops@example.com", "OpsPass123").user.role is Role.ADMINISTRATOR

    def test_reset_is_refused_outside_demo_mode(self, container: ServiceContainer) -> None:
        with pytest.raises(PermissionDeniedError):
            container.reset_demo_data()

    def test_reset_restores_demo_data_and_keeps_the_configured_admin(
        self, settings: Settings, clock: FixedClock
    ) -> None:
        configured = replace(
            settings, demo_mode=True, admin_email="ops@example.com", admin_password="OpsPass123"
        )
        container = ServiceContainer(configured, storage=MemoryStorage(), clock=clock)
        container.bootstrap()
        register(container, "donor", "visitor@example.com")
        summary = container.reset_demo_data()
        assert summary.seeded
        with container.uow.read() as manager:
            assert manager.find_user_by_email("visitor@example.com") is None
            assert manager.find_user_by_email("ops@example.com") is not None

    def test_demo_accounts_cannot_change_password_or_profile(
        self, settings: Settings, clock: FixedClock
    ) -> None:
        container = ServiceContainer(
            replace(settings, demo_mode=True), storage=MemoryStorage(), clock=clock
        )
        container.bootstrap()
        user = container.auth.login("donor@foodbridge.demo", "Demo@1234").user
        with pytest.raises(PermissionDeniedError, match="Demo accounts"):
            container.auth.change_password(user.id, "Demo@1234", "Changed123")
        with pytest.raises(PermissionDeniedError):
            container.auth.update_profile(user.id, name="Hijacked")


class TestSeeder:
    @pytest.fixture
    def seeder(self, hasher: Any) -> DemoSeeder:
        return DemoSeeder(MemoryStorage(), hasher, ZoneInfo("Asia/Karachi"))

    def test_replayed_data_satisfies_every_rule(
        self, seeder: DemoSeeder, clock: FixedClock
    ) -> None:
        manager = seeder.build(clock.now())
        assert manager.integrity_problems() == []
        statuses = {d.status for d in manager.all_donations}
        assert statuses == set(DonationStatus)
        assert {r.status for r in manager.all_requests} == set(RequestStatus)
        assert any(r.closed_automatically for r in manager.all_requests)

    def test_the_brief_quantity_example_is_included(
        self, seeder: DemoSeeder, clock: FixedClock
    ) -> None:
        manager = seeder.build(clock.now())
        pulao = manager.find_donations(query="Vegetable Pulao")[0]
        approved = sorted(r.quantity for r in pulao.requests if r.status is RequestStatus.APPROVED)
        assert (pulao.quantity, approved, pulao.available_quantity) == (30, [10, 15], 5)

    def test_all_activity_lies_in_the_past(self, seeder: DemoSeeder, clock: FixedClock) -> None:
        manager = seeder.build(clock.now())
        moments = [e.at for d in manager.all_donations for e in d.timeline]
        moments += [e.at for r in manager.all_requests for e in r.timeline]
        assert max(moments) <= clock.now()

    def test_seeding_never_overwrites_without_reset(self, seeder: DemoSeeder) -> None:
        assert seeder.seed().seeded
        assert not seeder.seed().seeded
        assert seeder.seed(reset=True).seeded

    def test_demo_accounts_cover_every_role(self, seeder: DemoSeeder) -> None:
        roles = {account.role for account in seeder.demo_accounts()}
        assert roles == {Role.DONOR, Role.CHARITY, Role.ADMINISTRATOR}
        assert all(email.endswith("@foodbridge.demo") for email in seeder.demo_emails())
