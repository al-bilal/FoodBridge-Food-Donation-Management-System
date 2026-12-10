"""Endpoints anyone may call: health, app configuration and public impact figures."""

from __future__ import annotations

from fastapi import APIRouter, Query

from foodbridge import __version__
from foodbridge.api import schemas
from foodbridge.api.dependencies import ContainerDep, presenter_for
from foodbridge.api.routing import SecureRoute
from foodbridge.domain.donation import FoodDonation
from foodbridge.domain.enums import DonationStatus, DonorType, FoodCategory, FoodUnit, RequestStatus
from foodbridge.domain.manager import DonationManager
from foodbridge.domain.request import FoodRequest
from foodbridge.domain.users import User
from foodbridge.domain.values import ContactInfo, FoodItem

router = APIRouter(prefix="/api", tags=["public"], route_class=SecureRoute)


def _choices(
    enum_cls: type[FoodCategory | FoodUnit | DonorType | DonationStatus | RequestStatus],
) -> list[schemas.Choice]:
    return [schemas.Choice(value=member.value, label=member.label) for member in enum_cls]


LIMITS = {
    "quantity_min": FoodDonation.MIN_QUANTITY,
    "quantity_max": FoodDonation.MAX_QUANTITY,
    "listing_days_ahead_max": FoodDonation.MAX_DAYS_AHEAD,
    "shelf_life_days_max": FoodDonation.MAX_SHELF_LIFE_DAYS,
    "food_name_min": FoodItem.NAME_MIN_LENGTH,
    "food_name_max": FoodItem.NAME_MAX_LENGTH,
    "description_max": FoodDonation.DESCRIPTION_MAX_LENGTH,
    "pickup_address_max": FoodDonation.PICKUP_MAX_LENGTH,
    "expiry_reason_min": FoodDonation.REASON_MIN_LENGTH,
    "expiry_reason_max": FoodDonation.REASON_MAX_LENGTH,
    "request_note_max": FoodRequest.NOTE_MAX_LENGTH,
    "reject_reason_min": FoodRequest.REASON_MIN_LENGTH,
    "reject_reason_max": FoodRequest.REASON_MAX_LENGTH,
    "user_name_min": User.NAME_MIN_LENGTH,
    "user_name_max": User.NAME_MAX_LENGTH,
    "password_min": User.PASSWORD_MIN_LENGTH,
    "password_max": User.PASSWORD_MAX_LENGTH,
    "city_max": ContactInfo.CITY_MAX_LENGTH,
    "address_max": ContactInfo.ADDRESS_MAX_LENGTH,
    "search_max": DonationManager.SEARCH_MAX_LENGTH,
}


@router.get("/health", response_model=schemas.HealthOut)
def health(container: ContainerDep) -> schemas.HealthOut:
    settings = container.settings
    return schemas.HealthOut(
        status="ok",
        version=__version__,
        environment=settings.environment,
        storage=container.storage.name,
        demo_mode=settings.demo_mode,
    )


@router.get("/config", response_model=schemas.PublicConfigOut)
def app_config(container: ContainerDep) -> schemas.PublicConfigOut:
    """Everything the frontend needs to build its forms: options, limits and demo logins."""
    demo_mode = container.settings.demo_mode
    accounts = (
        [
            schemas.DemoAccountOut(
                role=account.role.value,
                role_label=account.role.label,
                name=account.name,
                email=account.email,
                password=account.password,
            )
            for account in container.seeder.demo_accounts()
        ]
        if demo_mode
        else []
    )
    return schemas.PublicConfigOut(
        app_name="FoodBridge",
        version=__version__,
        demo_mode=demo_mode,
        demo_accounts=accounts,
        categories=_choices(FoodCategory),
        units=_choices(FoodUnit),
        donor_types=_choices(DonorType),
        donation_statuses=_choices(DonationStatus),
        request_statuses=_choices(RequestStatus),
        limits=LIMITS,
    )


@router.get("/public/impact", response_model=schemas.PublicImpactOut)
def public_impact(container: ContainerDep) -> schemas.PublicImpactOut:
    return presenter_for(container, None).impact(container.insights.public_impact())


@router.get("/public/donations", response_model=list[schemas.PublicDonationOut])
def latest_donations(
    container: ContainerDep, limit: int = Query(6, ge=1, le=12)
) -> list[schemas.PublicDonationOut]:
    """The newest open donations, without donor names or addresses."""
    presenter = presenter_for(container, None)
    return [presenter.public_donation(d) for d in container.insights.latest_open_donations(limit)]
