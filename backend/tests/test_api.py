"""HTTP API: sessions, CSRF, role checks, privacy, workflows, errors and exports.

These tests drive the real FastAPI application (routing, dependencies, schemas,
error handlers) against in-memory storage and a fixed clock.
"""

from __future__ import annotations

import csv
import io
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from foodbridge.api.app import create_app
from foodbridge.api.routes.admin import csv_safe
from foodbridge.config import Settings
from foodbridge.container import ServiceContainer
from foodbridge.domain.clock import FixedClock
from foodbridge.domain.exceptions import StorageError
from foodbridge.storage.memory_storage import MemoryStorage
from tests.conftest import PASSWORD, ApiClient


def donation_body(clock: FixedClock, **overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "food_name": "Vegetable Pulao",
        "category": "prepared_meals",
        "unit": "meals",
        "quantity": 30,
        "donation_date": clock.today().isoformat(),
        "expiry_date": (clock.today() + timedelta(days=2)).isoformat(),
        "description": "Sealed trays",
        "pickup_address": "Gate 2, Main Boulevard",
    }
    body.update(overrides)
    return body


class World:
    """One donor, two charities and an administrator, each with their own browser session."""

    def __init__(self, container: ServiceContainer, clock: FixedClock) -> None:
        app = create_app(container=container)
        self.clock = clock
        self.donor = ApiClient(app)
        self.charity = ApiClient(app)
        self.other_charity = ApiClient(app)
        self.admin = ApiClient(app)
        self.anonymous = ApiClient(app)
        self.donor.register("donor")
        self.charity.register("charity")
        self.other_charity.register(
            "charity", email="second@example.com", registration_number="PK-TST-0002"
        )
        container.auth.create_administrator(
            name="Site Admin", email="admin@example.com", password=PASSWORD
        )
        self.admin.login("admin@example.com")

    def list_donation(self, **overrides: Any) -> dict[str, Any]:
        response = self.donor.post(
            "/api/donor/donations", json=donation_body(self.clock, **overrides)
        )
        assert response.status_code == 201, response.text
        return dict(response.json())

    def ask(
        self, donation_id: str, quantity: int, client: ApiClient | None = None
    ) -> dict[str, Any]:
        response = (client or self.charity).post(
            "/api/charity/requests", json={"donation_id": donation_id, "quantity": quantity}
        )
        assert response.status_code == 201, response.text
        return dict(response.json())

    def approve(self, request_id: str) -> dict[str, Any]:
        response = self.admin.post(f"/api/admin/requests/{request_id}/approve")
        assert response.status_code == 200, response.text
        return dict(response.json())


@pytest.fixture
def world(container: ServiceContainer, clock: FixedClock) -> World:
    return World(container, clock)


def error_of(response: Any) -> dict[str, Any]:
    return dict(response.json()["error"])


class TestPublicEndpoints:
    def test_health_and_security_headers(self, client: ApiClient) -> None:
        response = client.get("/api/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"

    def test_config_hides_demo_accounts_outside_demo_mode(self, client: ApiClient) -> None:
        config = client.get("/api/config").json()
        assert config["demo_mode"] is False
        assert config["demo_accounts"] == []
        assert config["limits"]["quantity_max"] == 10_000
        assert {c["value"] for c in config["units"]} == {"meals", "kg", "litres", "items"}

    def test_config_offers_demo_accounts_in_demo_mode(
        self, settings: Settings, clock: FixedClock
    ) -> None:
        demo = ServiceContainer(
            replace(settings, demo_mode=True), storage=MemoryStorage(), clock=clock
        )
        with ApiClient(create_app(container=demo)) as client:
            accounts = client.get("/api/config").json()["demo_accounts"]
            assert {a["role"] for a in accounts} == {"donor", "charity", "administrator"}
            for account in accounts:
                client.login(account["email"], account["password"])

    def test_public_feed_never_names_donors(self, world: World) -> None:
        world.list_donation()
        feed = world.anonymous.get("/api/public/donations").json()
        assert [item["food_name"] for item in feed] == ["Vegetable Pulao"]
        assert not {"donor", "donor_name", "pickup_address"} & set(feed[0])
        assert world.anonymous.get("/api/public/impact").json()["open_donations"] == 1

    def test_unknown_api_path_is_a_json_404(self, client: ApiClient) -> None:
        response = client.get("/api/does-not-exist")
        assert response.status_code == 404
        assert error_of(response)["code"] == "not_found"

    def test_openapi_schema_is_served(self, client: ApiClient) -> None:
        paths = client.get("/api/openapi.json").json()["paths"]
        assert "/api/admin/requests/{request_id}/approve" in paths


class TestSessions:
    def test_register_sets_an_http_only_cookie(self, client: ApiClient) -> None:
        response = client.post(
            "/api/auth/register",
            json={
                "role": "donor",
                "name": "Green Bowl",
                "email": "bowl@example.com",
                "password": PASSWORD,
                "phone": "+92 300 1234567",
                "city": "Lahore",
                "donor_type": "restaurant",
            },
        )
        cookie = response.headers["set-cookie"].lower()
        assert "httponly" in cookie
        assert "samesite=lax" in cookie
        assert "password" not in response.text.lower()
        assert client.get("/api/auth/session").json()["user"]["email"] == "bowl@example.com"

    def test_secure_cookie_in_production_settings(
        self, settings: Settings, clock: FixedClock
    ) -> None:
        secure = ServiceContainer(
            replace(settings, cookie_secure=True), storage=MemoryStorage(), clock=clock
        )
        with ApiClient(create_app(container=secure)) as client:
            response = client.post(
                "/api/auth/register",
                json={
                    "role": "donor",
                    "name": "Green Bowl",
                    "email": "bowl@example.com",
                    "password": PASSWORD,
                    "phone": "+92 300 1234567",
                    "city": "Lahore",
                },
            )
            assert "secure" in response.headers["set-cookie"].lower()

    def test_logout_ends_the_session(self, world: World) -> None:
        assert world.donor.post("/api/auth/logout").status_code == 200
        assert world.donor.get("/api/auth/session").json() == {"user": None}
        assert world.donor.get("/api/donor/donations").status_code == 401

    def test_a_forged_cookie_is_discarded(self, client: ApiClient) -> None:
        client.cookies.set("foodbridge_session", "not-a-real-token")
        response = client.get("/api/auth/session")
        assert response.json() == {"user": None}
        assert "foodbridge_session" in response.headers["set-cookie"]

    def test_wrong_password_is_generic_and_throttled(self, world: World) -> None:
        body = {"email": "donor@example.com", "password": "Wrong1234"}
        first = world.anonymous.post("/api/auth/login", json=body)
        assert first.status_code == 401
        assert error_of(first)["message"] == "Incorrect email or password."
        for _ in range(7):
            world.anonymous.post("/api/auth/login", json=body)
        locked = world.anonymous.post("/api/auth/login", json=body)
        assert locked.status_code == 429
        assert int(locked.headers["retry-after"]) > 0

    def test_administrators_cannot_register_publicly(self, client: ApiClient) -> None:
        response = client.post(
            "/api/auth/register",
            json={
                "role": "administrator",
                "name": "Mallory",
                "email": "mallory@example.com",
                "password": PASSWORD,
                "phone": "+92 300 1234567",
                "city": "Lahore",
            },
        )
        assert response.status_code == 403

    def test_duplicate_email_conflicts(self, world: World) -> None:
        response = world.anonymous.post(
            "/api/auth/register",
            json={
                "role": "donor",
                "name": "Copy Cat",
                "email": "DONOR@example.com",
                "password": PASSWORD,
                "phone": "+92 300 1234567",
                "city": "Lahore",
            },
        )
        assert response.status_code == 409
        assert error_of(response)["code"] == "email_already_registered"

    def test_empty_registration_form(self, client: ApiClient) -> None:
        response = client.post("/api/auth/register", json={})
        assert response.status_code == 422
        fields = {detail["field"] for detail in error_of(response)["details"]}
        assert {"role", "name", "email", "password"} <= fields

    def test_unknown_fields_are_refused(self, client: ApiClient) -> None:
        response = client.post(
            "/api/auth/login",
            json={"email": "a@example.com", "password": PASSWORD, "role": "administrator"},
        )
        assert response.status_code == 422
        assert error_of(response)["field"] == "role"

    def test_profile_and_password_changes(self, world: World) -> None:
        updated = world.donor.patch("/api/account/profile", json={"city": "Karachi"})
        assert updated.status_code == 200
        assert updated.json()["city"] == "Karachi"
        wrong = world.donor.post(
            "/api/account/password",
            json={"current_password": "Nope12345", "new_password": "Another123"},
        )
        assert wrong.status_code == 422
        assert error_of(wrong)["field"] == "current_password"
        changed = world.donor.post(
            "/api/account/password",
            json={"current_password": PASSWORD, "new_password": "Another123"},
        )
        assert changed.status_code == 200
        assert world.donor.get("/api/dashboard").status_code == 200  # fresh cookie
        world.anonymous.login("donor@example.com", "Another123")


class TestCsrf:
    @pytest.mark.parametrize(
        "headers",
        [
            {"X-FoodBridge-Client": ""},
            {"X-FoodBridge-Client": "other"},
            {"Sec-Fetch-Site": "cross-site"},
        ],
    )
    def test_forged_requests_are_blocked(self, world: World, headers: dict[str, str]) -> None:
        response = world.donor.post(
            "/api/donor/donations", json=donation_body(world.clock), headers=headers
        )
        assert response.status_code == 403
        assert world.donor.get("/api/donor/donations").json() == []

    def test_plain_clients_without_the_header_cannot_write(
        self, container: ServiceContainer
    ) -> None:
        with TestClient(create_app(container=container)) as plain:
            response = plain.post(
                "/api/auth/login", json={"email": "a@example.com", "password": PASSWORD}
            )
            assert response.status_code == 403


class TestAuthorisation:
    @pytest.mark.parametrize(
        "path",
        [
            "/api/dashboard",
            "/api/donor/donations",
            "/api/charity/donations",
            "/api/admin/users",
            "/api/admin/reports/analytics",
        ],
    )
    def test_anonymous_users_get_401(self, world: World, path: str) -> None:
        assert world.anonymous.get(path).status_code == 401

    @pytest.mark.parametrize(
        ("who", "method", "path"),
        [
            ("donor", "GET", "/api/admin/users"),
            ("charity", "GET", "/api/admin/requests"),
            ("charity", "POST", "/api/admin/requests/REQ-1/approve"),
            ("donor", "POST", "/api/admin/demo/reset"),
            ("charity", "GET", "/api/donor/donations"),
            ("donor", "GET", "/api/charity/requests"),
            ("admin", "POST", "/api/charity/requests"),
        ],
    )
    def test_other_roles_get_403(self, world: World, who: str, method: str, path: str) -> None:
        client: ApiClient = getattr(world, who)
        body = {"donation_id": "DON-1", "quantity": 1} if method == "POST" else None
        assert client.request(method, path, json=body).status_code == 403

    def test_donors_cannot_touch_each_others_donations(
        self, world: World, container: ServiceContainer
    ) -> None:
        donation = world.list_donation()
        intruder = ApiClient(create_app(container=container))
        intruder.register("donor", email="intruder@example.com")
        url = f"/api/donor/donations/{donation['id']}"
        assert intruder.get(url).status_code == 403
        assert intruder.patch(url, json={"quantity": 1}).status_code == 403
        assert intruder.delete(url).status_code == 403
        assert intruder.post(f"{url}/expire", json={"reason": "mine now"}).status_code == 403
        assert world.donor.get(url).json()["quantity"] == 30

    def test_charities_cannot_read_each_others_requests(self, world: World) -> None:
        donation = world.list_donation()
        mine = world.ask(donation["id"], 5)
        assert world.other_charity.get(f"/api/charity/requests/{mine['id']}").status_code == 403
        assert world.other_charity.get("/api/charity/requests").json() == []

    def test_demo_reset_is_refused_outside_demo_mode(self, world: World) -> None:
        assert world.admin.post("/api/admin/demo/reset").status_code == 403


class TestDonationEndpoints:
    def test_create_update_delete(self, world: World) -> None:
        donation = world.list_donation()
        assert donation["status_label"] == "Available"
        assert donation["actions"] == {
            "can_edit": True,
            "can_delete": True,
            "can_expire": True,
            "can_request": False,
        }
        url = f"/api/donor/donations/{donation['id']}"
        updated = world.donor.patch(url, json={"quantity": 45, "food_name": "Chana Pulao"})
        assert (updated.json()["quantity"], updated.json()["food_name"]) == (45, "Chana Pulao")
        assert world.donor.delete(url).json() == {"message": "Chana Pulao was deleted."}
        assert world.donor.get(url).status_code == 404

    @pytest.mark.parametrize(
        ("overrides", "field"),
        [
            ({"quantity": 0}, "quantity"),
            ({"quantity": -4}, "quantity"),
            ({"quantity": 2.5}, "quantity"),
            ({"quantity": "ten"}, "quantity"),
            ({"food_name": "  "}, "food_name"),
            ({"category": "toys"}, "category"),
            ({"expiry_date": "2020-01-01"}, "expiry_date"),
            ({"donation_date": "yesterday"}, "donation_date"),
        ],
    )
    def test_invalid_donations(self, world: World, overrides: dict[str, Any], field: str) -> None:
        response = world.donor.post(
            "/api/donor/donations", json=donation_body(world.clock, **overrides)
        )
        assert response.status_code == 422
        assert error_of(response)["field"] == field

    def test_requested_donations_are_locked(self, world: World) -> None:
        donation = world.list_donation()
        world.ask(donation["id"], 5)
        url = f"/api/donor/donations/{donation['id']}"
        assert world.donor.patch(url, json={"quantity": 5}).status_code == 409
        assert error_of(world.donor.delete(url))["code"] == "donation_locked"

    def test_scopes_search_and_category(self, world: World) -> None:
        world.list_donation()
        world.list_donation(food_name="Naan", category="bakery", unit="items")
        assert len(world.donor.get("/api/donor/donations?scope=active").json()) == 2
        assert world.donor.get("/api/donor/donations?scope=history").json() == []
        names = [d["food_name"] for d in world.charity.get("/api/charity/donations?q=nAaN").json()]
        assert names == ["Naan"]
        bakery = world.charity.get("/api/charity/donations?category=bakery").json()
        assert [d["food_name"] for d in bakery] == ["Naan"]
        assert world.charity.get("/api/charity/donations?sort=sideways").status_code == 422
        assert world.charity.get("/api/charity/donations?category=toys").status_code == 422

    def test_mark_expired_closes_pending_requests(self, world: World) -> None:
        donation = world.list_donation()
        request = world.ask(donation["id"], 5)
        result = world.donor.post(
            f"/api/donor/donations/{donation['id']}/expire", json={"reason": "Fridge failed"}
        ).json()
        assert result["donation"]["status"] == "expired"
        assert [item["id"] for item in result["auto_closed"]] == [request["id"]]
        assert world.charity.get("/api/charity/donations").json() == []


class TestRequestWorkflow:
    def test_thirty_ten_fifteen_leaves_five(self, world: World) -> None:
        donation = world.list_donation(quantity=30)
        first = world.ask(donation["id"], 10)
        second = world.ask(donation["id"], 15, world.other_charity)
        world.approve(first["id"])
        world.approve(second["id"])
        detail = world.donor.get(f"/api/donor/donations/{donation['id']}").json()
        assert detail["available_quantity"] == 5
        assert detail["allocated_quantity"] == 25
        assert detail["status_label"] == "Partially Requested"

    def test_over_requests_and_duplicates(self, world: World) -> None:
        donation = world.list_donation(quantity=10)
        over = world.charity.post(
            "/api/charity/requests", json={"donation_id": donation["id"], "quantity": 11}
        )
        assert (over.status_code, error_of(over)["code"]) == (409, "insufficient_quantity")
        world.ask(donation["id"], 4)
        again = world.charity.post(
            "/api/charity/requests", json={"donation_id": donation["id"], "quantity": 4}
        )
        assert error_of(again)["code"] == "duplicate_request"

    def test_double_approval_rejection_and_completion(self, world: World) -> None:
        donation = world.list_donation(quantity=20)
        request = world.ask(donation["id"], 8)
        url = f"/api/admin/requests/{request['id']}"
        assert world.admin.post(f"{url}/complete").status_code == 409  # not approved yet
        world.approve(request["id"])
        twice = world.admin.post(f"{url}/approve")
        assert error_of(twice)["code"] == "invalid_status_transition"
        assert world.admin.post(f"{url}/reject", json={"reason": "late"}).status_code == 409
        done = world.admin.post(f"{url}/complete").json()
        assert done["request"]["status"] == "completed"
        detail = world.admin.get(f"/api/admin/donations/{donation['id']}").json()
        assert (detail["available_quantity"], detail["delivered_quantity"]) == (12, 8)

    def test_rejection_requires_a_reason_and_keeps_stock(self, world: World) -> None:
        donation = world.list_donation(quantity=20)
        request = world.ask(donation["id"], 8)
        url = f"/api/admin/requests/{request['id']}/reject"
        assert world.admin.post(url, json={"reason": ""}).status_code == 422
        rejected = world.admin.post(url, json={"reason": "Pickup not possible"}).json()
        assert rejected["request"]["decision_note"] == "Pickup not possible"
        detail = world.admin.get(f"/api/admin/donations/{donation['id']}").json()
        assert detail["available_quantity"] == 20

    def test_expired_donations_cannot_be_requested(self, world: World) -> None:
        donation = world.list_donation(expiry_date=world.clock.today().isoformat())
        world.clock.advance(days=1)
        response = world.charity.post(
            "/api/charity/requests", json={"donation_id": donation["id"], "quantity": 1}
        )
        assert error_of(response)["code"] == "donation_expired"

    def test_contact_details_appear_only_after_approval(self, world: World) -> None:
        donation = world.list_donation()
        charity_url = f"/api/charity/donations/{donation['id']}"
        before = world.charity.get(charity_url).json()["donation"]
        assert before["donor_contact"] is None
        assert before["pickup_address"] is None
        request = world.ask(donation["id"], 5)
        incoming = world.donor.get(f"/api/donor/requests/{request['id']}").json()
        assert incoming["charity_contact"] is None
        world.approve(request["id"])
        after = world.charity.get(charity_url).json()["donation"]
        assert after["donor_contact"]["email"] == "donor@example.com"
        assert after["pickup_address"] == "Gate 2, Main Boulevard"
        incoming = world.donor.get(f"/api/donor/requests/{request['id']}").json()
        assert incoming["charity_contact"]["email"] == "charity@example.com"
        other = world.other_charity.get(charity_url).json()["donation"]
        assert other["donor_contact"] is None
        assert other["requests"] == []  # never shows who else asked

    def test_lists_for_each_audience(self, world: World) -> None:
        donation = world.list_donation()
        world.ask(donation["id"], 5)
        assert len(world.donor.get("/api/donor/requests?status=pending").json()) == 1
        assert len(world.charity.get("/api/charity/requests?scope=active").json()) == 1
        assert world.charity.get("/api/charity/requests?scope=history").json() == []
        assert len(world.admin.get("/api/admin/requests?q=pulao").json()) == 1
        assert world.admin.get("/api/admin/requests?status=bogus").status_code == 422


class TestDashboardsAndAdmin:
    def test_dashboard_matches_the_role(self, world: World) -> None:
        assert world.donor.get("/api/dashboard").json()["role"] == "donor"
        assert world.charity.get("/api/dashboard").json()["role"] == "charity"
        assert world.admin.get("/api/dashboard").json()["role"] == "administrator"

    def test_user_management(self, world: World) -> None:
        users = world.admin.get("/api/admin/users").json()
        assert len(users) == 4
        assert all("password" not in key for user in users for key in user)
        donors = world.admin.get("/api/admin/users?role=donor").json()
        assert [u["role"] for u in donors] == ["donor"]
        detail = world.admin.get(f"/api/admin/users/{donors[0]['id']}").json()
        assert detail["user"]["email"] == "donor@example.com"
        assert world.admin.get("/api/admin/users/DNR-NOPE").status_code == 404

    def test_admin_removes_invalid_listings(self, world: World) -> None:
        donation = world.list_donation()
        url = f"/api/admin/donations/{donation['id']}"
        assert len(world.admin.get("/api/admin/donations?status=available").json()) == 1
        assert world.admin.delete(url).status_code == 200
        assert world.admin.get(url).status_code == 404

    def test_analytics(self, world: World) -> None:
        donation = world.list_donation()
        world.approve(world.ask(donation["id"], 5)["id"])
        report = world.admin.get("/api/admin/reports/analytics").json()
        assert report["overview"]["total_users"] == 4
        assert report["performance"]["approved"] == 1
        assert len(report["weekly"]) == 8

    @pytest.mark.parametrize("dataset", ["donations", "requests", "users"])
    def test_csv_exports(self, world: World, dataset: str) -> None:
        world.list_donation(food_name="=HYPERLINK(1)")
        response = world.admin.get(f"/api/admin/reports/export/{dataset}")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/csv")
        assert "attachment" in response.headers["content-disposition"]
        rows = list(csv.reader(io.StringIO(response.text.lstrip("﻿"))))
        assert rows
        assert not any(cell.startswith(("=", "+", "@")) for row in rows[1:] for cell in row)

    def test_unknown_export(self, world: World) -> None:
        assert world.admin.get("/api/admin/reports/export/secrets").status_code == 422

    def test_csv_formula_neutralising(self) -> None:
        assert csv_safe("=1+1") == "'=1+1"
        assert csv_safe("Rice") == "Rice"

    def test_demo_reset(self, settings: Settings, clock: FixedClock) -> None:
        demo = ServiceContainer(
            replace(settings, demo_mode=True), storage=MemoryStorage(), clock=clock
        )
        with ApiClient(create_app(container=demo)) as client:
            client.login("admin@foodbridge.demo", "Admin@1234")
            response = client.post("/api/admin/demo/reset")
            assert response.status_code == 200
            assert "20 donations" in response.json()["message"]


class TestFailuresAndFrontend:
    def test_storage_failures_are_not_leaked(
        self, container: ServiceContainer, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def broken() -> None:
            raise StorageError("secret host name db.internal:5432 refused")

        with ApiClient(create_app(container=container)) as client:
            client.get("/api/health")
            monkeypatch.setattr(container.storage, "read", broken)
            response = client.get("/api/public/impact")
            assert response.status_code == 503
            assert "db.internal" not in response.text

    def test_unexpected_errors_are_generic(
        self, container: ServiceContainer, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def explode() -> None:
            raise RuntimeError("internal detail")

        monkeypatch.setattr(container.insights, "public_impact", explode)
        client = ApiClient(create_app(container=container), raise_server_exceptions=False)
        response = client.get("/api/public/impact")
        assert response.status_code == 500
        assert "internal detail" not in response.text

    def test_wrong_method(self, client: ApiClient) -> None:
        assert client.put("/api/health").status_code in {404, 405}

    def test_built_frontend_is_served_with_spa_fallback(
        self, settings: Settings, clock: FixedClock, tmp_path: Path
    ) -> None:
        dist = tmp_path / "dist"
        (dist / "assets").mkdir(parents=True)
        (dist / "index.html").write_text("<!doctype html><title>FoodBridge</title>", "utf-8")
        (dist / "assets" / "app.js").write_text("console.log(1)", "utf-8")
        built = ServiceContainer(
            replace(settings, frontend_dist=dist), storage=MemoryStorage(), clock=clock
        )
        with ApiClient(create_app(container=built)) as client:
            html = {"Accept": "text/html"}
            assert "FoodBridge" in client.get("/", headers=html).text
            assert "FoodBridge" in client.get("/donor/donations", headers=html).text
            assert client.get("/assets/app.js").status_code == 200
            assert client.get("/assets/missing.js").status_code == 404
            assert (
                client.get("/api/nope", headers=html)
                .headers["content-type"]
                .startswith("application/json")
            )
