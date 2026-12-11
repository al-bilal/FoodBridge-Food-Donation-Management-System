"""What a single-server host such as Render relies on."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from foodbridge.api.app import create_app
from foodbridge.api.security_headers import CONTENT_SECURITY_POLICY, SITE_HEADERS
from foodbridge.config import PROJECT_DIR, Settings
from foodbridge.container import ServiceContainer
from foodbridge.domain.exceptions import ConfigurationError


def client_for(settings: Settings) -> TestClient:
    return TestClient(create_app(container=ServiceContainer(settings)))


@pytest.fixture
def built(settings: Settings, tmp_path: Path) -> Settings:
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist" / "index.html").write_text("<title>FoodBridge</title>", encoding="utf-8")
    return settings.with_overrides(frontend_dist=tmp_path / "dist")


def test_pages_are_served_with_security_headers(built: Settings) -> None:
    response = client_for(built).get("/how-it-works", headers={"Accept": "text/html"})
    assert response.status_code == 200
    assert "FoodBridge" in response.text
    assert response.headers["Content-Security-Policy"] == CONTENT_SECURITY_POLICY
    for name, value in SITE_HEADERS.items():
        assert response.headers[name] == value
    assert "Strict-Transport-Security" not in response.headers


def test_api_keeps_its_own_headers(built: Settings) -> None:
    response = client_for(built).get("/api/health")
    assert response.headers["Referrer-Policy"] == "same-origin"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "Content-Security-Policy" not in response.headers


def test_production_asks_browsers_to_stay_on_https(built: Settings) -> None:
    production = built.with_overrides(environment="production", cookie_secure=True)
    assert "Strict-Transport-Security" in client_for(production).get("/").headers


def test_vercel_leaves_headers_to_its_cdn(built: Settings) -> None:
    vercel = Settings(
        environment="production",
        storage_backend="postgres",
        database_url="postgresql://h/db",
        secret_key=built.secret_key,
        frontend_dist=built.frontend_dist,
        on_vercel=True,
    )
    assert "Content-Security-Policy" not in client_for(vercel).get("/").headers


def test_headers_match_vercel_json() -> None:
    config: dict[str, Any] = json.loads((PROJECT_DIR / "vercel.json").read_text(encoding="utf-8"))
    declared = {h["key"]: h["value"] for rule in config["headers"] for h in rule["headers"]}
    assert declared == {**SITE_HEADERS, "Content-Security-Policy": CONTENT_SECURITY_POLICY}


def test_weak_admin_password_is_reported_as_configuration(settings: Settings) -> None:
    weak = settings.with_overrides(admin_email="root@example.com", admin_password="short")
    with pytest.raises(ConfigurationError, match=r"FOODBRIDGE_ADMIN_.*8 characters"):
        ServiceContainer(weak).bootstrap()
