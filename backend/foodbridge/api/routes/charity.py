"""Charity endpoints: discover open donations, request food, follow their requests."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from foodbridge.api import schemas
from foodbridge.api.dependencies import CharityUser, ContainerDep, presenter_for, verify_csrf
from foodbridge.api.routing import SecureRoute

router = APIRouter(
    prefix="/api/charity",
    tags=["charity"],
    route_class=SecureRoute,
    dependencies=[Depends(verify_csrf)],
)

SearchText = Annotated[str, Query(max_length=80)]
Choice = Annotated[str | None, Query(max_length=40)]


@router.get("/donations", response_model=list[schemas.DonationOut])
def browse_donations(
    charity: CharityUser,
    container: ContainerDep,
    q: SearchText = "",
    category: Choice = None,
    sort: Annotated[str, Query(max_length=20)] = "expiry",
) -> list[schemas.DonationOut]:
    """Open donations (not expired, food still available), soonest expiry first by default."""
    donations = container.charities.browse(charity.id, query=q, category=category, sort=sort)
    presenter = presenter_for(container, charity)
    return [presenter.donation(donation) for donation in donations]


@router.get("/donations/{donation_id}", response_model=schemas.CharityDonationViewOut)
def view_donation(
    donation_id: str, charity: CharityUser, container: ContainerDep
) -> schemas.CharityDonationViewOut:
    view = container.charities.view_donation(charity.id, donation_id)
    presenter = presenter_for(container, charity)
    return schemas.CharityDonationViewOut(
        donation=presenter.donation_detail(view.donation),
        my_requests=[presenter.request(request) for request in view.my_requests],
        can_request=view.can_request,
    )


@router.post(
    "/requests", status_code=status.HTTP_201_CREATED, response_model=schemas.RequestDetailOut
)
def submit_request(
    body: schemas.FoodRequestIn, charity: CharityUser, container: ContainerDep
) -> schemas.RequestDetailOut:
    request = container.charities.submit_request(
        charity.id, body.donation_id, body.quantity, body.note
    )
    return presenter_for(container, charity).request_detail(request)


@router.get("/requests", response_model=list[schemas.RequestOut])
def list_requests(
    charity: CharityUser,
    container: ContainerDep,
    scope: Annotated[str, Query(max_length=20)] = "all",
    status: Choice = None,
    q: SearchText = "",
) -> list[schemas.RequestOut]:
    requests = container.charities.list_requests(charity.id, scope=scope, status=status, query=q)
    presenter = presenter_for(container, charity)
    return [presenter.request(request) for request in requests]


@router.get("/requests/{request_id}", response_model=schemas.RequestDetailOut)
def get_request(
    request_id: str, charity: CharityUser, container: ContainerDep
) -> schemas.RequestDetailOut:
    request = container.charities.get_request(charity.id, request_id)
    return presenter_for(container, charity).request_detail(request)
