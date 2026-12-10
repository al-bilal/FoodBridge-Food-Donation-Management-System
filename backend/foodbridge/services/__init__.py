"""Application services: each public method is one use case run in one Unit of Work."""

from foodbridge.services.admin_service import AdminService, UserActivity
from foodbridge.services.auth_service import AuthResult, AuthService
from foodbridge.services.base import Service
from foodbridge.services.charity_service import CharityService, DonationView
from foodbridge.services.donor_service import DonorService
from foodbridge.services.insight_service import Dashboard, InsightService
from foodbridge.services.unit_of_work import UnitOfWork

__all__ = [
    "AdminService",
    "AuthResult",
    "AuthService",
    "CharityService",
    "Dashboard",
    "DonationView",
    "DonorService",
    "InsightService",
    "Service",
    "UnitOfWork",
    "UserActivity",
]
