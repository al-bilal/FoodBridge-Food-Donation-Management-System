"""Shared fixtures: a fixed clock, fast password hashing, factories and an API client."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from foodbridge.api.app import create_app
from foodbridge.config import Settings
from foodbridge.container import ServiceContainer
from foodbridge.domain import (
    Administrator,
    Charity,
    DonationManager,
    Donor,
    FoodDonation,
    FoodRequest,
    Role,
)
from foodbridge.domain.clock import FixedClock
from foodbridge.security.passwords import PasswordHasher
from foodbridge.storage.memory_storage import MemoryStorage

PASSWORD = "Secret123"
START = datetime(2026, 3, 2, 9, 0, tzinfo=UTC)  # a Monday morning


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(START)


@pytest.fixture
def today(clock: FixedClock) -> date:
    return clock.today()


@pytest.fixture(scope="session")
def hasher() -> PasswordHasher:
    return PasswordHasher(iterations=1_000)  # fast hashing keeps the suite quick


@pytest.fixture
def manager(clock: FixedClock) -> DonationManager:
    return DonationManager(clock)


class Factory:
    """Creates valid users, donations and requests with sensible defaults."""

    def __init__(self, manager: DonationManager, hasher: PasswordHasher) -> None:
        self.manager = manager
        self.hasher = hasher
        self._counter = 0

    def _next(self) -> int:
        self._counter += 1
        return self._counter

    def donor(self, **overrides: Any) -> Donor:
        n = self._next()
        fields: dict[str, Any] = {
            "name": f"Donor {n}",
            "email": f"donor{n}@example.com",
            "password": PASSWORD,
            "phone": "+92 300 1234567",
            "city": "Lahore",
            "donor_type": "restaurant",
        }
        fields.update(overrides)
        user = self.manager.register_user(Role.DONOR, hasher=self.hasher, **fields)
        assert isinstance(user, Donor)
        return user

    def charity(self, **overrides: Any) -> Charity:
        n = self._next()
        fields: dict[str, Any] = {
            "name": f"Charity {n}",
            "email": f"charity{n}@example.org",
            "password": PASSWORD,
            "phone": "+92 300 7654321",
            "city": "Lahore",
            "registration_number": f"PK-TST-{n:04d}",
        }
        fields.update(overrides)
        user = self.manager.register_user(Role.CHARITY, hasher=self.hasher, **fields)
        assert isinstance(user, Charity)
        return user

    def admin(self, **overrides: Any) -> Administrator:
        n = self._next()
        fields: dict[str, Any] = {
            "name": f"Admin {n}",
            "email": f"admin{n}@example.net",
            "password": PASSWORD,
        }
        fields.update(overrides)
        return self.manager.create_administrator(hasher=self.hasher, **fields)

    def donation(self, donor: Donor | None = None, **overrides: Any) -> FoodDonation:
        today = self.manager.today()
        fields: dict[str, Any] = {
            "food_name": "Vegetable Pulao",
            "category": "prepared_meals",
            "unit": "meals",
            "quantity": 30,
            "donation_date": today,
            "expiry_date": today + timedelta(days=2),
        }
        fields.update(overrides)
        return self.manager.create_donation(donor or self.donor(), **fields)

    def request(
        self,
        donation: FoodDonation,
        charity: Charity | None = None,
        quantity: int = 10,
        note: str = "",
    ) -> FoodRequest:
        return self.manager.submit_request(charity or self.charity(), donation.id, quantity, note)


@pytest.fixture
def make(manager: DonationManager, hasher: PasswordHasher) -> Factory:
    return Factory(manager, hasher)


# ------------------------------------------------------------------ API --


@pytest.fixture
def settings(tmp_path: Any) -> Settings:
    return Settings(
        environment="test",
        storage_backend="memory",
        secret_key="test-secret-key-that-is-long-enough-123",
        demo_mode=False,
        password_iterations=1_000,
        timezone_name="UTC",
        frontend_dist=tmp_path / "no-frontend",
    )


@pytest.fixture
def container(settings: Settings, clock: FixedClock) -> ServiceContainer:
    return ServiceContainer(settings, storage=MemoryStorage(), clock=clock)


class ApiClient(TestClient):
    """A TestClient that sends the CSRF header by default, like the real frontend."""

    def request(self, method: str, url: Any, **kwargs: Any) -> Any:  # type: ignore[override]
        headers = dict(kwargs.pop("headers", None) or {})
        headers.setdefault("X-FoodBridge-Client", "web")
        return super().request(method, url, headers=headers, **kwargs)

    def register(self, role: str = "donor", **overrides: Any) -> dict[str, Any]:
        body: dict[str, Any] = {
            "role": role,
            "name": f"Test {role.title()}",
            "email": f"{role}@example.com",
            "password": PASSWORD,
            "phone": "+92 300 1234567",
            "city": "Lahore",
        }
        if role == "donor":
            body["donor_type"] = "restaurant"
        if role == "charity":
            body["registration_number"] = "PK-TST-0001"
        body.update(overrides)
        response = self.post("/api/auth/register", json=body)
        assert response.status_code == 201, response.text
        return dict(response.json()["user"])

    def login(self, email: str, password: str = PASSWORD) -> dict[str, Any]:
        response = self.post("/api/auth/login", json={"email": email, "password": password})
        assert response.status_code == 200, response.text
        return dict(response.json()["user"])


@pytest.fixture
def client(container: ServiceContainer) -> Iterator[ApiClient]:
    with ApiClient(create_app(container=container)) as test_client:
        yield test_client


@pytest.fixture
def api_admin(container: ServiceContainer) -> Administrator:
    """An administrator created the secure way (not through the API)."""
    return container.auth.create_administrator(
        name="Site Admin", email="admin@example.com", password=PASSWORD
    )


# ------------------------------------------------------------- PostgreSQL --


@pytest.fixture(scope="session")
def postgres_url(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    """A throw-away PostgreSQL server (via the ``pgserver`` package), or skip the test."""
    pgserver = pytest.importorskip("pgserver", reason="install the postgres-tests extra")
    try:
        server = pgserver.get_server(tmp_path_factory.mktemp("pgdata"), cleanup_mode="stop")
    except Exception as exc:  # pragma: no cover - depends on the machine
        pytest.skip(f"Could not start a local PostgreSQL server: {exc}")
    try:
        yield str(server.get_uri())
    finally:
        server.cleanup()


@pytest.fixture
def postgres_storage(postgres_url: str) -> Iterator[Any]:
    """PostgresStorage on empty tables (dropped again after the test)."""
    import psycopg

    from foodbridge.storage.postgres_storage import PostgresStorage

    def drop_tables() -> None:
        with psycopg.connect(postgres_url, autocommit=True) as conn:
            conn.execute("DROP TABLE IF EXISTS fb_users, fb_donations, fb_requests, fb_meta")

    drop_tables()
    yield PostgresStorage(postgres_url)
    drop_tables()
