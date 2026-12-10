"""Administrator endpoints: accounts, all donations, the request workflow and reports."""

from __future__ import annotations

import csv
import io
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from foodbridge.api import schemas
from foodbridge.api.dependencies import AdminUser, ContainerDep, presenter_for, verify_csrf
from foodbridge.api.routing import SecureRoute

router = APIRouter(
    prefix="/api/admin",
    tags=["administrator"],
    route_class=SecureRoute,
    dependencies=[Depends(verify_csrf)],
)

SearchText = Annotated[str, Query(max_length=80)]
Choice = Annotated[str | None, Query(max_length=40)]

# Spreadsheet programs treat cells starting with these characters as formulas.
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def csv_safe(value: str) -> str:
    """Neutralise spreadsheet formulas in exported text (CSV injection)."""
    return f"'{value}" if value.startswith(_FORMULA_PREFIXES) else value


# ----------------------------------------------------------------- accounts --


@router.get("/users", response_model=list[schemas.UserOut])
def list_users(
    admin: AdminUser, container: ContainerDep, role: Choice = None, q: SearchText = ""
) -> list[schemas.UserOut]:
    presenter = presenter_for(container, admin)
    return [
        presenter.user(user) for user in container.admin.list_users(admin.id, role=role, query=q)
    ]


@router.get("/users/{user_id}", response_model=schemas.UserActivityOut)
def get_user(user_id: str, admin: AdminUser, container: ContainerDep) -> schemas.UserActivityOut:
    activity = container.admin.get_user(admin.id, user_id)
    presenter = presenter_for(container, admin)
    return schemas.UserActivityOut(
        user=presenter.user(activity.user),
        donations=[presenter.donation(donation) for donation in activity.donations],
        requests=[presenter.request(request) for request in activity.requests],
    )


# ---------------------------------------------------------------- donations --


@router.get("/donations", response_model=list[schemas.DonationOut])
def list_donations(
    admin: AdminUser,
    container: ContainerDep,
    status: Choice = None,
    q: SearchText = "",
    category: Choice = None,
    sort: Annotated[str, Query(max_length=20)] = "newest",
) -> list[schemas.DonationOut]:
    donations = container.admin.list_donations(
        admin.id, status=status, query=q, category=category, sort=sort
    )
    presenter = presenter_for(container, admin)
    return [presenter.donation(donation) for donation in donations]


@router.get("/donations/{donation_id}", response_model=schemas.DonationDetailOut)
def get_donation(
    donation_id: str, admin: AdminUser, container: ContainerDep
) -> schemas.DonationDetailOut:
    donation = container.admin.get_donation(admin.id, donation_id)
    return presenter_for(container, admin).donation_detail(donation)


@router.post("/donations/{donation_id}/expire", response_model=schemas.DonationActionResultOut)
def expire_donation(
    donation_id: str, body: schemas.ReasonIn, admin: AdminUser, container: ContainerDep
) -> schemas.DonationActionResultOut:
    outcome = container.admin.expire_donation(admin.id, donation_id, body.reason)
    return presenter_for(container, admin).donation_outcome(outcome)


@router.delete("/donations/{donation_id}", response_model=schemas.MessageOut)
def delete_donation(
    donation_id: str, admin: AdminUser, container: ContainerDep
) -> schemas.MessageOut:
    donation = container.admin.delete_donation(admin.id, donation_id)
    return schemas.MessageOut(message=f"{donation.food_name} was removed.")


# ----------------------------------------------------------------- requests --


@router.get("/requests", response_model=list[schemas.RequestOut])
def list_requests(
    admin: AdminUser, container: ContainerDep, status: Choice = None, q: SearchText = ""
) -> list[schemas.RequestOut]:
    presenter = presenter_for(container, admin)
    requests = container.admin.list_requests(admin.id, status=status, query=q)
    return [presenter.request(request) for request in requests]


@router.get("/requests/{request_id}", response_model=schemas.RequestDetailOut)
def get_request(
    request_id: str, admin: AdminUser, container: ContainerDep
) -> schemas.RequestDetailOut:
    request = container.admin.get_request(admin.id, request_id)
    return presenter_for(container, admin).request_detail(request)


@router.post("/requests/{request_id}/approve", response_model=schemas.RequestActionResultOut)
def approve_request(
    request_id: str, admin: AdminUser, container: ContainerDep
) -> schemas.RequestActionResultOut:
    outcome = container.admin.approve_request(admin.id, request_id)
    return presenter_for(container, admin).request_outcome(outcome)


@router.post("/requests/{request_id}/reject", response_model=schemas.RequestActionResultOut)
def reject_request(
    request_id: str, body: schemas.ReasonIn, admin: AdminUser, container: ContainerDep
) -> schemas.RequestActionResultOut:
    outcome = container.admin.reject_request(admin.id, request_id, body.reason)
    return presenter_for(container, admin).request_outcome(outcome)


@router.post("/requests/{request_id}/complete", response_model=schemas.RequestActionResultOut)
def complete_request(
    request_id: str, admin: AdminUser, container: ContainerDep
) -> schemas.RequestActionResultOut:
    """Confirm that the charity collected the food."""
    outcome = container.admin.complete_request(admin.id, request_id)
    return presenter_for(container, admin).request_outcome(outcome)


# ------------------------------------------------------------------ reports --


@router.get("/reports/analytics", response_model=schemas.AnalyticsOut)
def analytics(admin: AdminUser, container: ContainerDep) -> schemas.AnalyticsOut:
    return presenter_for(container, admin).analytics(container.admin.analytics(admin.id))


@router.get("/reports/export/{dataset}", response_class=Response)
def export_csv(dataset: str, admin: AdminUser, container: ContainerDep) -> Response:
    """Download donations, requests or users as a CSV file (opens in Excel)."""
    headers, rows = container.admin.export(admin.id, dataset)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    writer.writerows([csv_safe(cell) for cell in row] for row in rows)
    filename = f"foodbridge-{dataset}-{container.clock.today().isoformat()}.csv"
    return Response(
        content="﻿" + buffer.getvalue(),  # byte-order mark so Excel detects UTF-8
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# --------------------------------------------------------------------- demo --


@router.post("/demo/reset", response_model=schemas.MessageOut)
def reset_demo(admin: AdminUser, container: ContainerDep) -> schemas.MessageOut:
    """Restore the demonstration data (only available in demo mode)."""
    summary = container.reset_demo_data()
    return schemas.MessageOut(
        message=(
            f"Demo data restored: {summary.users} accounts, {summary.donations} donations "
            f"and {summary.requests} requests."
        )
    )
