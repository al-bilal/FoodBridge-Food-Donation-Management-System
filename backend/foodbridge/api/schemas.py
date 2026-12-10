"""Request and response shapes of the HTTP API (Pydantic models).

These are *data transfer objects*, not the domain model. Input models only check
types and generous size limits (protection against oversized payloads); every
business rule -- lengths, dates, quantities, permissions -- is enforced by the
domain classes, so it holds no matter how the domain is called.

Response models list their fields explicitly, so internal data (such as the
password hash in ``User.to_record()``) can never leak into a response.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

ShortText = Annotated[str, Field(max_length=300)]
LongText = Annotated[str, Field(max_length=2_000)]


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# ------------------------------------------------------------------- inputs --


class RegisterIn(InputModel):
    role: ShortText
    name: ShortText
    email: ShortText
    password: Annotated[str, Field(max_length=256)]
    phone: ShortText = ""
    city: ShortText = ""
    address: ShortText = ""
    donor_type: ShortText | None = None
    registration_number: ShortText | None = None


class LoginIn(InputModel):
    email: ShortText
    password: Annotated[str, Field(max_length=256)]


class ProfileIn(InputModel):
    name: ShortText | None = None
    phone: ShortText | None = None
    city: ShortText | None = None
    address: ShortText | None = None


class PasswordChangeIn(InputModel):
    current_password: Annotated[str, Field(max_length=256)]
    new_password: Annotated[str, Field(max_length=256)]


class DonationIn(InputModel):
    food_name: ShortText
    category: ShortText
    unit: ShortText
    quantity: int
    donation_date: date
    expiry_date: date
    description: LongText = ""
    pickup_address: ShortText = ""


class DonationUpdateIn(InputModel):
    food_name: ShortText | None = None
    category: ShortText | None = None
    unit: ShortText | None = None
    quantity: int | None = None
    donation_date: date | None = None
    expiry_date: date | None = None
    description: LongText | None = None
    pickup_address: ShortText | None = None


class FoodRequestIn(InputModel):
    donation_id: ShortText
    quantity: int
    note: LongText = ""


class ReasonIn(InputModel):
    reason: LongText


# ----------------------------------------------------------------- outputs --


class Choice(BaseModel):
    value: str
    label: str


class UserOut(BaseModel):
    id: str
    role: str
    role_label: str
    name: str
    email: str
    phone: str
    city: str
    address: str
    created_at: datetime
    donor_type: str | None = None
    donor_type_label: str | None = None
    registration_number: str | None = None
    permissions: list[str]
    is_demo_account: bool = False


class PartyOut(BaseModel):
    """Short description of a donor or charity shown next to donations and requests."""

    id: str
    name: str
    city: str
    detail: str


class ContactOut(BaseModel):
    name: str
    phone: str
    email: str
    address: str


class TimelineEventOut(BaseModel):
    at: datetime
    action: str
    message: str


class DonationActionsOut(BaseModel):
    can_edit: bool = False
    can_delete: bool = False
    can_expire: bool = False
    can_request: bool = False


class DonationOut(BaseModel):
    id: str
    food_name: str
    category: str
    category_label: str
    unit: str
    unit_label: str
    quantity: int
    allocated_quantity: int
    delivered_quantity: int
    pending_quantity: int
    available_quantity: int
    donation_date: date
    expiry_date: date
    days_until_expiry: int
    status: str
    status_label: str
    description: str
    expiry_note: str
    donor: PartyOut
    request_count: int
    pending_request_count: int
    created_at: datetime
    updated_at: datetime
    actions: DonationActionsOut


class RequestActionsOut(BaseModel):
    can_approve: bool = False
    can_reject: bool = False
    can_complete: bool = False


class DonationBriefOut(BaseModel):
    """The current state of a request's donation (``None`` if the donor deleted it)."""

    status: str
    status_label: str
    available_quantity: int
    expiry_date: date
    days_until_expiry: int


class RequestOut(BaseModel):
    id: str
    donation_id: str
    food_name: str
    category: str
    category_label: str
    unit: str
    quantity: int
    quantity_label: str
    note: str
    status: str
    status_label: str
    closed_automatically: bool
    decision_note: str
    created_at: datetime
    decided_at: datetime | None
    completed_at: datetime | None
    charity: PartyOut
    donor: PartyOut
    donation: DonationBriefOut | None
    actions: RequestActionsOut


class RequestDetailOut(RequestOut):
    """Contact details appear only once a request is approved (admins always see them)."""

    timeline: list[TimelineEventOut]
    pickup_address: str | None = None
    donor_contact: ContactOut | None = None
    charity_contact: ContactOut | None = None


class DonationDetailOut(DonationOut):
    pickup_address: str | None = None
    donor_contact: ContactOut | None = None
    requests: list[RequestOut] = Field(default_factory=list)
    timeline: list[TimelineEventOut] = Field(default_factory=list)


class AutoClosedOut(BaseModel):
    id: str
    charity_name: str
    quantity_label: str
    reason: str


class RequestActionResultOut(BaseModel):
    request: RequestDetailOut
    auto_closed: list[AutoClosedOut]


class DonationActionResultOut(BaseModel):
    donation: DonationDetailOut
    auto_closed: list[AutoClosedOut]


class CharityDonationViewOut(BaseModel):
    donation: DonationDetailOut
    my_requests: list[RequestOut]
    can_request: bool


class UserActivityOut(BaseModel):
    user: UserOut
    donations: list[DonationOut]
    requests: list[RequestOut]


class MessageOut(BaseModel):
    message: str


class SessionOut(BaseModel):
    """The signed-in user, or ``None`` for a visitor."""

    user: UserOut | None


# -------------------------------------------------------------- statistics --


class CountOut(BaseModel):
    value: str
    label: str
    count: int


class QuantityOut(BaseModel):
    unit: str
    label: str
    amount: int
    formatted: str


class UnitTotalsOut(BaseModel):
    unit: str
    label: str
    listed: int
    allocated: int
    delivered: int
    available: int
    expired: int


class OverviewOut(BaseModel):
    total_users: int
    total_donations: int
    total_requests: int
    users_by_role: list[CountOut]
    donations_by_status: list[CountOut]
    requests_by_status: list[CountOut]


class ActivityOut(BaseModel):
    at: datetime
    action: str
    message: str
    subject_type: str
    subject_id: str
    subject_label: str


class DonorDashboardOut(BaseModel):
    role: Literal["donor"]
    total_donations: int
    active_donations: int
    pending_requests: int
    awaiting_handover: int
    completed_handovers: int
    status_counts: list[CountOut]
    delivered: list[QuantityOut]
    expiring_soon: list[DonationOut]
    recent_requests: list[RequestOut]


class CharityDashboardOut(BaseModel):
    role: Literal["charity"]
    open_donations: int
    request_counts: list[CountOut]
    received: list[QuantityOut]
    recommended: list[DonationOut]
    recent_requests: list[RequestOut]


class AdminDashboardOut(BaseModel):
    role: Literal["administrator"]
    overview: OverviewOut
    awaiting_review: list[RequestOut]
    awaiting_handover: list[RequestOut]
    expiring_soon: list[DonationOut]
    recent_activity: list[ActivityOut]
    unit_totals: list[UnitTotalsOut]


DashboardOut = Annotated[
    DonorDashboardOut | CharityDashboardOut | AdminDashboardOut, Field(discriminator="role")
]


class CategoryStatOut(BaseModel):
    category: str
    label: str
    donations: int
    requests: int
    completed_requests: int


class WeeklyActivityOut(BaseModel):
    week_start: date
    donations: int
    requests: int
    completed: int


class PerformanceOut(BaseModel):
    total: int
    pending: int
    approved: int
    completed: int
    rejected_by_admin: int
    closed_automatically: int
    approval_rate: float | None
    average_decision_hours: float | None
    average_handover_hours: float | None


class LeaderOut(BaseModel):
    user_id: str
    name: str
    city: str
    activity_count: int
    handover_count: int
    delivered: list[QuantityOut]


class AnalyticsOut(BaseModel):
    generated_at: datetime
    overview: OverviewOut
    unit_totals: list[UnitTotalsOut]
    categories: list[CategoryStatOut]
    weekly: list[WeeklyActivityOut]
    performance: PerformanceOut
    top_donors: list[LeaderOut]
    top_charities: list[LeaderOut]


class PublicImpactOut(BaseModel):
    meals_delivered: int
    kilograms_delivered: int
    litres_delivered: int
    items_delivered: int
    handovers_completed: int
    donations_listed: int
    open_donations: int
    donors: int
    charities: int
    cities: int


class PublicDonationOut(BaseModel):
    """Anonymous view of an open donation for the public landing page."""

    id: str
    food_name: str
    category_label: str
    available_label: str
    donor_type_label: str
    city: str
    expiry_date: date
    days_until_expiry: int
    listed_at: datetime


class DemoAccountOut(BaseModel):
    role: str
    role_label: str
    name: str
    email: str
    password: str


class PublicConfigOut(BaseModel):
    app_name: str
    version: str
    demo_mode: bool
    demo_accounts: list[DemoAccountOut]
    categories: list[Choice]
    units: list[Choice]
    donor_types: list[Choice]
    donation_statuses: list[Choice]
    request_statuses: list[Choice]
    limits: dict[str, int]


class HealthOut(BaseModel):
    status: str
    version: str
    environment: str
    storage: str
    demo_mode: bool
