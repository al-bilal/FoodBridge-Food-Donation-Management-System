"""Dashboards (one per role, chosen polymorphically) and public impact figures."""

from __future__ import annotations

from foodbridge.domain.donation import FoodDonation
from foodbridge.domain.reports import (
    AdminDashboard,
    CharityDashboard,
    DonorDashboard,
    PublicImpact,
    ReportGenerator,
)
from foodbridge.services.base import Service

Dashboard = DonorDashboard | CharityDashboard | AdminDashboard


class InsightService(Service):
    PUBLIC_FEED_SIZE = 6

    def dashboard(self, user_id: str) -> Dashboard:
        """The same call works for every role: ``user.build_dashboard()`` is overridden
        by Donor, Charity and Administrator, so no ``if role == ...`` chain is needed."""
        with self._uow.read() as manager:
            user = manager.get_user(user_id)
            return ReportGenerator(manager).dashboard_for(user)

    def public_impact(self) -> PublicImpact:
        with self._uow.read() as manager:
            return ReportGenerator(manager).public_impact()

    def latest_open_donations(self, limit: int = PUBLIC_FEED_SIZE) -> list[FoodDonation]:
        """Newest donations still open for requests (shown anonymously on the landing page)."""
        with self._uow.read() as manager:
            return manager.browse_donations(sort="newest")[:limit]
