"""Donor endpoints: manage their own donations and see requests made for them."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from foodbridge.api import schemas
from foodbridge.api.dependencies import ContainerDep, DonorUser, presenter_for, verify_csrf
from foodbridge.api.routing import SecureRoute

router = APIRouter(
    prefix="/api/donor",
    tags=["donor"],
    route_class=SecureRoute,
    dependencies=[Depends(verify_csrf)],
)

SearchText = Annotated[str, Query(max_length=80)]
Choice = Annotated[str | None, Query(max_length=40)]


@router.get("/donations", response_model=list[schemas.DonationOut])
def list_donations(
    donor: DonorUser,
    container: ContainerDep,
    scope: Annotated[str, Query(max_length=20)] = "all",
    status: Choice = None,
    q: SearchText = "",
    category: Choice = None,
    sort: Annotated[str, Query(max_length=20)] = "newest",
) -> list[schemas.DonationOut]:
    donations = container.donors.list_donations(
        donor.id, scope=scope, status=status, query=q, category=category, sort=sort
    )
    presenter = presenter_for(container, donor)
    return [presenter.donation(donation) for donation in donations]


@router.post(
    "/donations", status_code=status.HTTP_201_CREATED, response_model=schemas.DonationDetailOut
)
def create_donation(
    body: schemas.DonationIn, donor: DonorUser, container: ContainerDep
) -> schemas.DonationDetailOut:
    donation = container.donors.create_donation(donor.id, **body.model_dump())
    return presenter_for(container, donor).donation_detail(donation)


@router.get("/donations/{donation_id}", response_model=schemas.DonationDetailOut)
def get_donation(
    donation_id: str, donor: DonorUser, container: ContainerDep
) -> schemas.DonationDetailOut:
    donation = container.donors.get_donation(donor.id, donation_id)
    return presenter_for(container, donor).donation_detail(donation)


@router.patch("/donations/{donation_id}", response_model=schemas.DonationDetailOut)
def update_donation(
    donation_id: str, body: schemas.DonationUpdateIn, donor: DonorUser, container: ContainerDep
) -> schemas.DonationDetailOut:
    donation = container.donors.update_donation(
        donor.id, donation_id, **body.model_dump(exclude_unset=True)
    )
    return presenter_for(container, donor).donation_detail(donation)


@router.delete("/donations/{donation_id}", response_model=schemas.MessageOut)
def delete_donation(
    donation_id: str, donor: DonorUser, container: ContainerDep
) -> schemas.MessageOut:
    donation = container.donors.delete_donation(donor.id, donation_id)
    return schemas.MessageOut(message=f"{donation.food_name} was deleted.")


@router.post("/donations/{donation_id}/expire", response_model=schemas.DonationActionResultOut)
def expire_donation(
    donation_id: str, body: schemas.ReasonIn, donor: DonorUser, container: ContainerDep
) -> schemas.DonationActionResultOut:
    """Withdraw the food that has not been reserved yet (for example, it spoiled)."""
    outcome = container.donors.expire_donation(donor.id, donation_id, body.reason)
    return presenter_for(container, donor).donation_outcome(outcome)


@router.get("/requests", response_model=list[schemas.RequestOut])
def incoming_requests(
    donor: DonorUser,
    container: ContainerDep,
    status: Choice = None,
    q: SearchText = "",
) -> list[schemas.RequestOut]:
    requests = container.donors.incoming_requests(donor.id, status=status, query=q)
    presenter = presenter_for(container, donor)
    return [presenter.request(request) for request in requests]


@router.get("/requests/{request_id}", response_model=schemas.RequestDetailOut)
def get_request(
    request_id: str, donor: DonorUser, container: ContainerDep
) -> schemas.RequestDetailOut:
    request = container.donors.get_request(donor.id, request_id)
    return presenter_for(container, donor).request_detail(request)
