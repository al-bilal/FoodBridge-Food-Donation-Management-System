"""Settings: safe defaults locally, and refusal of unsafe production configurations."""

from __future__ import annotations

from pathlib import Path

import pytest

from foodbridge import config
from foodbridge.config import Settings
from foodbridge.domain.exceptions import ConfigurationError

SECRET = "x" * 48


def settings_from(**env: str) -> Settings:
    return Settings.from_env(env, load_env_file=False)


class TestDefaults:
    def test_local_development_defaults(self) -> None:
        settings = settings_from(FOODBRIDGE_SECRET_KEY=SECRET)
        assert settings.environment == "development"
        assert settings.storage_backend == "json"
        assert settings.demo_mode is True
        assert settings.cookie_secure is False

    def test_database_url_selects_postgres(self) -> None:
        settings = settings_from(FOODBRIDGE_SECRET_KEY=SECRET, DATABASE_URL="postgresql://h/db")
        assert settings.storage_backend == "postgres"

    def test_production_defaults_are_strict(self) -> None:
        settings = settings_from(
            FOODBRIDGE_ENV="production",
            FOODBRIDGE_SECRET_KEY=SECRET,
            DATABASE_URL="postgres://h/db",
        )
        assert settings.demo_mode is False
        assert settings.cookie_secure is True

    def test_development_secret_is_generated_and_kept(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(config, "DEV_SECRET_FILE", tmp_path / ".dev-secret-key")
        first = settings_from().secret_key
        second = settings_from().secret_key
        assert len(first) >= 32
        assert first == second
        assert (tmp_path / ".dev-secret-key").read_text(encoding="utf-8") == first

    def test_secrets_are_hidden_from_repr(self) -> None:
        settings = settings_from(
            FOODBRIDGE_SECRET_KEY=SECRET,
            DATABASE_URL="postgresql://user:p4ssw0rd@host/db",
            FOODBRIDGE_ADMIN_EMAIL="root@example.com",
            FOODBRIDGE_ADMIN_PASSWORD="Adm1nPassword",
        )
        text = repr(settings)
        assert SECRET not in text
        assert "p4ssw0rd" not in text
        assert "Adm1nPassword" not in text


class TestRefusals:
    def test_production_requires_an_explicit_secret(self) -> None:
        with pytest.raises(ConfigurationError, match="FOODBRIDGE_SECRET_KEY"):
            settings_from(FOODBRIDGE_ENV="production", DATABASE_URL="postgresql://h/db")

    def test_vercel_refuses_file_storage(self) -> None:
        with pytest.raises(ConfigurationError, match="PostgreSQL"):
            settings_from(VERCEL="1", FOODBRIDGE_SECRET_KEY=SECRET)

    def test_vercel_with_a_database_is_accepted(self) -> None:
        settings = settings_from(
            VERCEL="1", FOODBRIDGE_SECRET_KEY=SECRET, POSTGRES_URL="postgresql://h/db"
        )
        assert (settings.on_vercel, settings.environment, settings.storage_backend) == (
            True,
            "production",
            "postgres",
        )

    @pytest.mark.parametrize("storage", ["json", "memory"])
    def test_render_refuses_temporary_storage(self, storage: str) -> None:
        with pytest.raises(ConfigurationError, match=r"Render.*PostgreSQL"):
            settings_from(RENDER="true", FOODBRIDGE_SECRET_KEY=SECRET, FOODBRIDGE_STORAGE=storage)

    def test_render_is_production_without_being_told(self) -> None:
        settings = settings_from(
            RENDER="true", FOODBRIDGE_SECRET_KEY=SECRET, DATABASE_URL="postgresql://h/db"
        )
        assert settings.platform == "Render"
        assert settings.environment == "production"
        assert settings.demo_mode is False
        assert settings.cookie_secure is True

    def test_postgres_needs_a_url(self) -> None:
        with pytest.raises(ConfigurationError, match="DATABASE_URL"):
            settings_from(FOODBRIDGE_SECRET_KEY=SECRET, FOODBRIDGE_STORAGE="postgres")

    def test_admin_email_and_password_go_together(self) -> None:
        with pytest.raises(ConfigurationError, match="both"):
            settings_from(FOODBRIDGE_SECRET_KEY=SECRET, FOODBRIDGE_ADMIN_EMAIL="a@example.com")

    @pytest.mark.parametrize(
        ("name", "value"),
        [
            ("FOODBRIDGE_ENV", "staging"),
            ("FOODBRIDGE_STORAGE", "excel"),
            ("FOODBRIDGE_DEMO_MODE", "perhaps"),
            ("FOODBRIDGE_SESSION_HOURS", "-1"),
            ("FOODBRIDGE_SESSION_HOURS", "eight"),
            ("FOODBRIDGE_TIMEZONE", "Mars/Olympus_Mons"),
        ],
    )
    def test_invalid_values_are_reported(self, name: str, value: str) -> None:
        with pytest.raises(ConfigurationError):
            settings_from(FOODBRIDGE_SECRET_KEY=SECRET, **{name: value})

    def test_with_overrides_revalidates(self) -> None:
        settings = settings_from(FOODBRIDGE_SECRET_KEY=SECRET)
        with pytest.raises(ConfigurationError):
            settings.with_overrides(storage_backend="postgres")
