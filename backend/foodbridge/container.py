"""Composition root: creates and connects every object the application needs.

Keeping all of the wiring here means the rest of the code receives its
collaborators (storage, clock, hasher...) instead of creating them, which is what
makes the services easy to test with an in-memory store and a fixed clock.
"""

from __future__ import annotations

import logging
import threading
from datetime import timedelta

from foodbridge.config import Settings
from foodbridge.domain.clock import Clock, SystemClock
from foodbridge.domain.exceptions import (
    ConfigurationError,
    PermissionDeniedError,
    ValidationError,
)
from foodbridge.security.passwords import PasswordHasher
from foodbridge.security.throttle import LoginThrottle
from foodbridge.security.tokens import TokenService
from foodbridge.seed.seeder import DemoSeeder, SeedSummary
from foodbridge.services.admin_service import AdminService
from foodbridge.services.auth_service import AuthService
from foodbridge.services.charity_service import CharityService
from foodbridge.services.donor_service import DonorService
from foodbridge.services.insight_service import InsightService
from foodbridge.services.unit_of_work import UnitOfWork
from foodbridge.storage.base import StorageBackend
from foodbridge.storage.factory import create_storage

logger = logging.getLogger("foodbridge")


class ServiceContainer:
    def __init__(
        self,
        settings: Settings,
        *,
        storage: StorageBackend | None = None,
        clock: Clock | None = None,
    ) -> None:
        self.settings = settings
        self.clock = clock if clock is not None else SystemClock(settings.timezone)
        self.storage = storage if storage is not None else create_storage(settings)
        self.hasher = PasswordHasher(settings.password_iterations)
        self.tokens = TokenService(settings.secret_key, timedelta(hours=settings.session_hours))
        self.seeder = DemoSeeder(self.storage, self.hasher, settings.timezone)
        self.uow = UnitOfWork(self.storage, self.clock)

        # Shared demo accounts cannot change their password or profile.
        self.protected_emails = self.seeder.demo_emails() if settings.demo_mode else frozenset()
        self.auth = AuthService(
            self.uow,
            self.hasher,
            self.tokens,
            protected_emails=self.protected_emails,
            throttle=LoginThrottle(),
        )
        self.donors = DonorService(self.uow)
        self.charities = CharityService(self.uow)
        self.admin = AdminService(self.uow)
        self.insights = InsightService(self.uow)

        self._ready = threading.Event()
        self._bootstrap_lock = threading.Lock()

    def bootstrap(self) -> None:
        """One-time start-up work, safe to call on every request (it runs only once).

        1. prepare the storage (folders or database tables);
        2. in demo mode, load the demonstration data into an *empty* store;
        3. if FOODBRIDGE_ADMIN_EMAIL/PASSWORD are set, make sure that administrator exists.
        """
        if self._ready.is_set():
            return
        with self._bootstrap_lock:
            if self._ready.is_set():  # another thread finished while we waited
                return
            self.storage.initialize()
            if self.settings.demo_mode:
                summary = self.seeder.seed(reset=False, now=self.clock.now())
                if summary.seeded:
                    logger.info(
                        "Loaded demo data: %s users, %s donations, %s requests.",
                        summary.users,
                        summary.donations,
                        summary.requests,
                    )
            self._ensure_configured_admin()
            self._ready.set()

    def reset_demo_data(self) -> SeedSummary:
        """Replace all data with a fresh copy of the demonstration data (demo mode only)."""
        if not self.settings.demo_mode:
            raise PermissionDeniedError("Resetting data is only possible in demo mode.")
        summary = self.seeder.seed(reset=True, now=self.clock.now())
        self._ensure_configured_admin()
        return summary

    def _ensure_configured_admin(self) -> None:
        settings = self.settings
        if not (settings.admin_email and settings.admin_password):
            return
        try:
            created = self.auth.ensure_administrator(
                name=settings.admin_name,
                email=settings.admin_email,
                password=settings.admin_password,
            )
        except ValidationError as exc:
            # A configuration mistake, so the operator needs to see it in the server log.
            raise ConfigurationError(
                f"The FOODBRIDGE_ADMIN_* settings are not valid: {exc.message}"
            ) from None
        if created is not None:
            logger.info("Created the configured administrator account %s.", created.email)
