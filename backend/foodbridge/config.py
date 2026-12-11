"""Application settings, read from environment variables (and a local ``.env`` file).

Every value has a safe development default, so ``python -m foodbridge serve``
works with no configuration at all. Production deployments must set a few values
explicitly; :meth:`Settings.validate` refuses to start otherwise, rather than
running in an unsafe or data-losing configuration.

See ``.env.example`` for the full list.
"""

from __future__ import annotations

import os
import secrets
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime, tzinfo
from pathlib import Path
from typing import Any, ClassVar
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from foodbridge.domain.exceptions import ConfigurationError

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BACKEND_DIR.parent
DEFAULT_DATA_FILE = BACKEND_DIR / "data" / "foodbridge.json"
DEFAULT_FRONTEND_DIST = PROJECT_DIR / "frontend" / "dist"
DEV_SECRET_FILE = BACKEND_DIR / "data" / ".dev-secret-key"

_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off"}


def _as_bool(value: str | None, default: bool, name: str) -> bool:
    if value is None or value.strip() == "":
        return default
    lowered = value.strip().lower()
    if lowered in _TRUE:
        return True
    if lowered in _FALSE:
        return False
    raise ConfigurationError(f"{name} must be true or false (got {value!r}).")


def _as_number(value: str | None, default: float, name: str, minimum: float) -> float:
    if value is None or value.strip() == "":
        return default
    try:
        number = float(value)
    except ValueError:
        raise ConfigurationError(f"{name} must be a number (got {value!r}).") from None
    if number < minimum:
        raise ConfigurationError(f"{name} must be at least {minimum}.")
    return number


@dataclass(frozen=True, slots=True)
class Settings:
    """Immutable application configuration."""

    ENVIRONMENTS: ClassVar[tuple[str, ...]] = ("development", "production", "test")
    STORAGE_BACKENDS: ClassVar[tuple[str, ...]] = ("json", "postgres", "memory")

    environment: str = "development"
    storage_backend: str = "json"
    data_file: Path = DEFAULT_DATA_FILE
    database_url: str = field(default="", repr=False)
    secret_key: str = field(default="", repr=False)
    session_hours: float = 8.0
    cookie_secure: bool = False
    demo_mode: bool = True
    admin_email: str = ""
    admin_password: str = field(default="", repr=False)
    admin_name: str = "FoodBridge Administrator"
    timezone_name: str = ""
    password_iterations: int = 600_000
    frontend_dist: Path = DEFAULT_FRONTEND_DIST
    on_vercel: bool = False
    on_render: bool = False

    # ------------------------------------------------------------- creation --

    @classmethod
    def from_env(
        cls, env: Mapping[str, str] | None = None, *, load_env_file: bool = True
    ) -> Settings:
        """Build settings from ``env`` (default: the process environment)."""
        if env is None:
            if load_env_file:
                cls._load_dotenv()
            env = os.environ
        get = env.get

        on_vercel = bool(get("VERCEL") or get("VERCEL_ENV"))
        on_render = bool(get("RENDER"))
        hosted = on_vercel or on_render
        environment = (get("FOODBRIDGE_ENV") or ("production" if hosted else "development")).lower()
        if environment not in cls.ENVIRONMENTS:
            raise ConfigurationError(
                f"FOODBRIDGE_ENV must be one of {', '.join(cls.ENVIRONMENTS)} "
                f"(got {environment!r})."
            )
        production = environment == "production"
        database_url = get("DATABASE_URL") or get("POSTGRES_URL") or ""
        storage = (get("FOODBRIDGE_STORAGE") or ("postgres" if database_url else "json")).lower()

        settings = cls(
            environment=environment,
            storage_backend=storage,
            data_file=Path(get("FOODBRIDGE_DATA_FILE") or DEFAULT_DATA_FILE),
            database_url=database_url,
            secret_key=get("FOODBRIDGE_SECRET_KEY") or "",
            session_hours=_as_number(
                get("FOODBRIDGE_SESSION_HOURS"), 8.0, "FOODBRIDGE_SESSION_HOURS", 0.25
            ),
            cookie_secure=_as_bool(
                get("FOODBRIDGE_COOKIE_SECURE"), production, "FOODBRIDGE_COOKIE_SECURE"
            ),
            demo_mode=_as_bool(get("FOODBRIDGE_DEMO_MODE"), not production, "FOODBRIDGE_DEMO_MODE"),
            admin_email=(get("FOODBRIDGE_ADMIN_EMAIL") or "").strip(),
            admin_password=get("FOODBRIDGE_ADMIN_PASSWORD") or "",
            admin_name=(get("FOODBRIDGE_ADMIN_NAME") or "FoodBridge Administrator").strip(),
            timezone_name=(get("FOODBRIDGE_TIMEZONE") or "").strip(),
            password_iterations=int(
                _as_number(
                    get("FOODBRIDGE_PASSWORD_ITERATIONS"),
                    600_000,
                    "FOODBRIDGE_PASSWORD_ITERATIONS",
                    1_000,
                )
            ),
            frontend_dist=Path(get("FOODBRIDGE_FRONTEND_DIST") or DEFAULT_FRONTEND_DIST),
            on_vercel=on_vercel,
            on_render=on_render,
        )
        if not settings.secret_key and not production:
            settings = replace(settings, secret_key=cls._development_secret())
        settings.validate()
        return settings

    @staticmethod
    def _load_dotenv() -> None:
        """Load ``.env`` from the project root for local development (never overrides real env)."""
        try:
            from dotenv import load_dotenv
        except ImportError:  # pragma: no cover - python-dotenv is a declared dependency
            return
        load_dotenv(PROJECT_DIR / ".env", override=False)

    @staticmethod
    def _development_secret() -> str:
        """A random signing key kept in the git-ignored data folder.

        Saving it means local sessions survive a server restart.
        """
        try:
            if DEV_SECRET_FILE.exists():
                stored = DEV_SECRET_FILE.read_text(encoding="utf-8").strip()
                if len(stored) >= 32:
                    return stored
            DEV_SECRET_FILE.parent.mkdir(parents=True, exist_ok=True)
            secret = secrets.token_urlsafe(48)
            DEV_SECRET_FILE.write_text(secret, encoding="utf-8")
            return secret
        except OSError:
            return secrets.token_urlsafe(48)  # read-only disk: sessions last until restart

    # ----------------------------------------------------------- validation --

    def validate(self) -> None:
        """Refuse configurations that would be insecure or silently lose data."""
        if self.storage_backend not in self.STORAGE_BACKENDS:
            raise ConfigurationError(
                f"FOODBRIDGE_STORAGE must be one of {', '.join(self.STORAGE_BACKENDS)}."
            )
        if self.storage_backend == "postgres" and not self.database_url:
            raise ConfigurationError("FOODBRIDGE_STORAGE=postgres requires DATABASE_URL.")
        if self.platform and self.storage_backend != "postgres":
            raise ConfigurationError(
                f"{self.platform}'s filesystem is temporary, so file or memory storage would "
                "lose data. Connect a PostgreSQL database and set DATABASE_URL."
            )
        if len(self.secret_key) < 32:
            raise ConfigurationError(
                "FOODBRIDGE_SECRET_KEY must be set to a random value of at least 32 characters "
                '(generate one with: python -c "import secrets; print(secrets.token_urlsafe(48))").'
            )
        if bool(self.admin_email) != bool(self.admin_password):
            raise ConfigurationError(
                "Set both FOODBRIDGE_ADMIN_EMAIL and FOODBRIDGE_ADMIN_PASSWORD, or neither."
            )
        self.timezone  # noqa: B018 - raises ConfigurationError for an unknown timezone

    # ------------------------------------------------------------ properties --

    @property
    def platform(self) -> str:
        """The hosting platform that was detected, or an empty string."""
        if self.on_vercel:
            return "Vercel"
        return "Render" if self.on_render else ""

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def timezone(self) -> tzinfo:
        """The configured IANA timezone, or this computer's local timezone by default."""
        if not self.timezone_name:
            local = datetime.now().astimezone().tzinfo
            return local if local is not None else ZoneInfo("UTC")
        try:
            return ZoneInfo(self.timezone_name)
        except (ZoneInfoNotFoundError, ValueError):
            raise ConfigurationError(f"Unknown timezone {self.timezone_name!r}.") from None

    def with_overrides(self, **changes: Any) -> Settings:
        """Copy with some values replaced (used by tests)."""
        updated = replace(self, **changes)
        updated.validate()
        return updated
