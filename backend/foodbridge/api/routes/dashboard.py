"""One dashboard endpoint for every role (the domain picks the right one polymorphically)."""

from __future__ import annotations

from fastapi import APIRouter

from foodbridge.api import schemas
from foodbridge.api.dependencies import ContainerDep, CurrentUser, presenter_for
from foodbridge.api.routing import SecureRoute

router = APIRouter(prefix="/api", tags=["dashboard"], route_class=SecureRoute)


@router.get("/dashboard", response_model=schemas.DashboardOut)
def dashboard(
    user: CurrentUser, container: ContainerDep
) -> schemas.DonorDashboardOut | schemas.CharityDashboardOut | schemas.AdminDashboardOut:
    data = container.insights.dashboard(user.id)
    return presenter_for(container, user).dashboard(data)
