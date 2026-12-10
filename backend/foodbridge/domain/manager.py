"""DonationManager: the single entry point for FoodBridge business operations.

The manager *holds* every user, donation and request in dictionaries keyed by id
(an *identity map*). Asking twice for the same id returns the very same object,
so ``manager.get_donation(x) is manager.get_donation(x)`` is ``True``.

It enforces the rules that involve several objects at once -- ownership, unique
emails, one pending request per charity and donation -- and delegates the rules
that belong to a single object (quantities, status transitions) to that object.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from types import MappingProxyType
from typing import Any, ClassVar, Generic, TypeVar

from foodbridge.domain.clock import Clock
from foodbridge.domain.donation import FoodDonation
from foodbridge.domain.enums import (
    DonationStatus,
    FoodCategory,
    FoodUnit,
    Permission,
    RequestStatus,
    Role,
)
from foodbridge.domain.exceptions import (
    AuthenticationError,
    DuplicateEmailError,
    DuplicateRequestError,
    NotFoundError,
    PermissionDeniedError,
    ValidationError,
)
from foodbridge.domain.request import FoodRequest
from foodbridge.domain.users import Administrator, Charity, Donor, PasswordHashing, User
from foodbridge.domain.validation import coerce_enum
from foodbridge.domain.values import ContactInfo, FoodItem

T = TypeVar("T")
U = TypeVar("U", bound=User)


@dataclass(frozen=True, slots=True)
class Outcome(Generic[T]):
    """The result of an operation plus requests the system closed as a side effect."""

    subject: T
    auto_closed: tuple[FoodRequest, ...] = ()


class DonationManager:
    """Coordinates users, donations and food requests."""

    SEARCH_MAX_LENGTH: ClassVar[int] = 80

    # Sort orders: name -> (key function, newest-first?). The keys are lambdas.
    DONATION_SORTS: ClassVar[Mapping[str, tuple[Callable[[FoodDonation], Any], bool]]] = (
        MappingProxyType(
            {
                "newest": (lambda d: d.created_at, True),
                "expiry": (lambda d: (d.expiry_date, d.created_at), False),
                "quantity": (lambda d: d.available_quantity, True),
                "name": (lambda d: d.food_name.casefold(), False),
            }
        )
    )

    def __init__(
        self,
        clock: Clock,
        *,
        users: Iterable[User] = (),
        donations: Iterable[FoodDonation] = (),
        requests: Iterable[FoodRequest] = (),
    ) -> None:
        self._clock = clock
        self._users: dict[str, User] = {}
        self._user_ids_by_email: dict[str, str] = {}
        self._donations: dict[str, FoodDonation] = {}
        self._requests: dict[str, FoodRequest] = {}
        for user in users:
            self.add_user(user)
        for donation in donations:
            self._donations[donation.id] = donation
        for request in requests:
            self._requests[request.id] = request

    def __repr__(self) -> str:
        return (
            f"<DonationManager users={len(self._users)} donations={len(self._donations)} "
            f"requests={len(self._requests)}>"
        )

    # ------------------------------------------------------------------ time --

    @property
    def clock(self) -> Clock:
        return self._clock

    def now(self) -> datetime:
        return self._clock.now()

    def today(self) -> date:
        return self._clock.today()

    # ---------------------------------------------------------- collections --

    @property
    def all_users(self) -> tuple[User, ...]:
        return tuple(self._users.values())

    @property
    def all_donations(self) -> tuple[FoodDonation, ...]:
        return tuple(self._donations.values())

    @property
    def all_requests(self) -> tuple[FoodRequest, ...]:
        return tuple(self._requests.values())

    # ----------------------------------------------------------------- users --

    def register_user(
        self,
        role: Role | str,
        *,
        name: str,
        email: str,
        password: str,
        hasher: PasswordHashing,
        phone: str = "",
        city: str = "",
        address: str = "",
        **profile: Any,
    ) -> User:
        """Public sign-up. Only roles that allow self-registration are accepted."""
        user_cls = User.class_for_role(role)
        if not user_cls.SELF_REGISTRATION:
            raise PermissionDeniedError(
                "Administrator accounts cannot be created through public registration."
            )
        return self._create_user(
            user_cls,
            name=name,
            email=email,
            password=password,
            hasher=hasher,
            contact=ContactInfo(phone=phone, city=city, address=address),
            **profile,
        )

    def create_administrator(
        self,
        *,
        name: str,
        email: str,
        password: str,
        hasher: PasswordHashing,
        phone: str = "",
        city: str = "",
    ) -> Administrator:
        """Used only by the secure bootstrap (CLI / environment), never by the public API."""
        return self._create_user(
            Administrator,
            name=name,
            email=email,
            password=password,
            hasher=hasher,
            contact=ContactInfo(phone=phone, city=city),
        )

    def _create_user(
        self,
        user_cls: type[U],
        *,
        name: str,
        email: str,
        password: str,
        hasher: PasswordHashing,
        contact: ContactInfo,
        **profile: Any,
    ) -> U:
        normalized = User.normalize_email(email)
        if normalized in self._user_ids_by_email:
            raise DuplicateEmailError(
                "An account with this email address already exists.", field="email"
            )
        user_cls.clean_name(name)
        user_cls.validate_password_strength(password)
        accepted = {key: value for key, value in profile.items() if key in user_cls.PROFILE_FIELDS}
        user = user_cls(
            name, normalized, hasher.hash(password), contact, created_at=self.now(), **accepted
        )
        self.add_user(user)
        return user

    def add_user(self, user: User) -> None:
        """Add an existing account object (loaded or imported), keeping emails unique."""
        if user.id in self._users:
            raise ValueError(f"Duplicate user id {user.id}")
        if user.email in self._user_ids_by_email:
            raise DuplicateEmailError(
                "An account with this email address already exists.", field="email"
            )
        self._users[user.id] = user
        self._user_ids_by_email[user.email] = user.id

    def authenticate(self, email: str, password: str, hasher: PasswordHashing) -> User:
        """Return the user for valid credentials; the error never reveals which part was wrong."""
        try:
            normalized = User.normalize_email(email)
        except ValidationError:
            normalized = ""
        user = self._users.get(self._user_ids_by_email.get(normalized, ""))
        if user is None:
            hasher.hash(password or "-")  # same work as a real check: no timing hint
            raise AuthenticationError("Incorrect email or password.")
        if not user.verify_password(password, hasher):
            raise AuthenticationError("Incorrect email or password.")
        return user

    def get_user(self, user_id: str) -> User:
        try:
            return self._users[user_id]
        except KeyError:
            raise NotFoundError.for_entity("User", user_id) from None

    def find_user_by_email(self, email: str) -> User | None:
        try:
            normalized = User.normalize_email(email)
        except ValidationError:
            return None
        user_id = self._user_ids_by_email.get(normalized)
        return self._users[user_id] if user_id else None

    def users(self, *roles: Role, query: str = "") -> list[User]:
        """Users with any of ``roles`` (all roles when none are given), newest first."""
        needle = self._normalize_query(query)
        selected = [
            user
            for user in self._users.values()
            if (not roles or user.role in roles)
            and (
                not needle
                or needle in user.name.casefold()
                or needle in user.email
                or needle in user.contact.city.casefold()
            )
        ]
        return sorted(selected, key=lambda user: user.created_at, reverse=True)

    def has_administrator(self) -> bool:
        return any(isinstance(user, Administrator) for user in self._users.values())

    # ------------------------------------------------------------- donations --

    def create_donation(
        self,
        donor: User,
        *,
        food_name: str,
        category: FoodCategory | str,
        unit: FoodUnit | str,
        quantity: int,
        donation_date: date,
        expiry_date: date,
        description: str = "",
        pickup_address: str = "",
    ) -> FoodDonation:
        donor.require(Permission.CREATE_DONATION, "list donations")
        if not isinstance(donor, Donor):
            raise PermissionDeniedError("Only donor accounts can list donations.")
        food = FoodItem.of(food_name, category, unit)
        quantity = FoodDonation.validate_quantity(quantity)
        FoodDonation.validate_dates(donation_date, expiry_date)
        FoodDonation.check_listing_dates(
            self.today(), donation_date=donation_date, expiry_date=expiry_date
        )
        donation = FoodDonation(
            donor,
            food,
            quantity,
            donation_date,
            expiry_date,
            description=description,
            pickup_address=pickup_address,
            created_at=self.now(),
        )
        donation.record_listing()
        self._donations[donation.id] = donation
        return donation

    def get_donation(self, donation_id: str) -> FoodDonation:
        try:
            return self._donations[donation_id]
        except KeyError:
            raise NotFoundError.for_entity("Donation", donation_id) from None

    def get_donation_for(self, user: User, donation_id: str) -> FoodDonation:
        """Fetch a donation the user is allowed to see in detail."""
        donation = self.get_donation(donation_id)
        if user.can(Permission.MANAGE_ALL_DONATIONS) or donation.donor == user:
            return donation
        if user.can(Permission.BROWSE_DONATIONS):
            has_request = any(request.charity == user for request in donation.requests)
            if has_request or donation.accepts_requests(self.today()):
                return donation
        raise PermissionDeniedError("You do not have access to this donation.")

    def update_donation(
        self,
        actor: User,
        donation_id: str,
        *,
        food_name: str | None = None,
        category: FoodCategory | str | None = None,
        unit: FoodUnit | str | None = None,
        quantity: int | None = None,
        donation_date: date | None = None,
        expiry_date: date | None = None,
        description: str | None = None,
        pickup_address: str | None = None,
    ) -> FoodDonation:
        """Edit a listing. Only its own donor may do this, and only while it is unrequested."""
        donation = self.get_donation(donation_id)
        actor.require(Permission.MANAGE_OWN_DONATIONS, "edit donations")
        if donation.donor != actor:
            raise PermissionDeniedError("You can only edit your own donations.")
        food = None
        if food_name is not None or category is not None or unit is not None:
            food = FoodItem.of(
                food_name if food_name is not None else donation.food_name,
                category if category is not None else donation.category,
                unit if unit is not None else donation.unit,
            )
        donation.update_details(
            at=self.now(),
            today=self.today(),
            actor_id=actor.id,
            food=food,
            quantity=quantity,
            donation_date=donation_date,
            expiry_date=expiry_date,
            description=description,
            pickup_address=pickup_address,
        )
        return donation

    def delete_donation(self, actor: User, donation_id: str) -> FoodDonation:
        donation = self.get_donation(donation_id)
        self._authorize_donation_change(actor, donation, "delete donations")
        donation.ensure_deletable()
        donation.release_requests()
        del self._donations[donation.id]
        return donation

    def expire_donation(self, actor: User, donation_id: str, reason: str) -> Outcome[FoodDonation]:
        donation = self.get_donation(donation_id)
        self._authorize_donation_change(actor, donation, "mark donations as expired")
        closed = donation.mark_expired(
            at=self.now(), today=self.today(), actor_id=actor.id, reason=reason
        )
        return Outcome(donation, tuple(closed))

    def _authorize_donation_change(self, actor: User, donation: FoodDonation, action: str) -> None:
        """Administrators may manage any donation; donors only their own."""
        if actor.can(Permission.MANAGE_ALL_DONATIONS):
            return
        actor.require(Permission.MANAGE_OWN_DONATIONS, action)
        if donation.donor != actor:
            raise PermissionDeniedError("You can only manage your own donations.")

    def find_donations(
        self,
        *statuses: DonationStatus,
        query: str = "",
        category: FoodCategory | str | None = None,
        donor: User | None = None,
        sort: str = "newest",
    ) -> list[FoodDonation]:
        """Filter donations by any of ``statuses``, a food-name search and a category."""
        needle = self._normalize_query(query)
        wanted = (
            coerce_enum(FoodCategory, category, field="category", label="food category")
            if category
            else None
        )
        matches = [
            donation
            for donation in self._donations.values()
            if (not statuses or donation.status in statuses)
            and (wanted is None or donation.category is wanted)
            and (donor is None or donation.donor == donor)
            and (not needle or needle in donation.food_name.casefold())
        ]
        return self._sorted(matches, sort)

    def browse_donations(
        self, *, query: str = "", category: FoodCategory | str | None = None, sort: str = "expiry"
    ) -> list[FoodDonation]:
        """What charities can request right now: open, unexpired, with stock left."""
        today = self.today()
        candidates = self.find_donations(
            DonationStatus.AVAILABLE,
            DonationStatus.PARTIALLY_REQUESTED,
            query=query,
            category=category,
            sort=sort,
        )
        return [donation for donation in candidates if donation.accepts_requests(today)]

    def _sorted(self, donations: list[FoodDonation], sort: str) -> list[FoodDonation]:
        try:
            key, newest_first = self.DONATION_SORTS[sort]
        except KeyError:
            raise ValidationError(f"Unknown sort order: {sort}.", field="sort") from None
        return sorted(donations, key=key, reverse=newest_first)

    # -------------------------------------------------------------- requests --

    def submit_request(
        self, charity: User, donation_id: str, quantity: int, note: str = ""
    ) -> FoodRequest:
        charity.require(Permission.SUBMIT_REQUEST, "request food")
        if not isinstance(charity, Charity):
            raise PermissionDeniedError("Only charity accounts can request food.")
        donation = self.get_donation(donation_id)
        quantity = FoodDonation.validate_quantity(quantity)
        donation.ensure_accepts_request(quantity, self.today())
        duplicate = next((r for r in donation.pending_requests if r.charity == charity), None)
        if duplicate is not None:
            raise DuplicateRequestError(
                f"You already have a pending request ({duplicate.id}) for this donation. "
                "Wait for it to be reviewed before requesting more."
            )
        now = self.now()
        request = FoodRequest(donation, charity, quantity, note=note, created_at=now)
        request.record_submission()
        donation.log_request_activity(
            now,
            "request_received",
            f"{charity.name} requested {request.format_quantity()} ({request.id}).",
            charity.id,
        )
        self._requests[request.id] = request
        return request

    def get_request(self, request_id: str) -> FoodRequest:
        try:
            return self._requests[request_id]
        except KeyError:
            raise NotFoundError.for_entity("Request", request_id) from None

    def get_request_for(self, user: User, request_id: str) -> FoodRequest:
        """Fetch a request the user may see: reviewers, its charity, or the donating donor."""
        request = self.get_request(request_id)
        if user.can(Permission.REVIEW_REQUESTS):
            return request
        if user.can(Permission.VIEW_OWN_REQUESTS) and request.charity == user:
            return request
        if user.can(Permission.VIEW_INCOMING_REQUESTS) and request.snapshot.donor_id == user.id:
            return request
        raise PermissionDeniedError("You do not have access to this request.")

    def approve_request(self, reviewer: User, request_id: str) -> Outcome[FoodRequest]:
        request = self.get_request(request_id)
        closed = request.approve(reviewer, at=self.now(), today=self.today())
        return Outcome(request, tuple(closed))

    def reject_request(self, reviewer: User, request_id: str, reason: str) -> Outcome[FoodRequest]:
        request = self.get_request(request_id)
        request.reject(reviewer, reason=reason, at=self.now())
        return Outcome(request)

    def complete_request(self, reviewer: User, request_id: str) -> Outcome[FoodRequest]:
        request = self.get_request(request_id)
        request.complete(reviewer, at=self.now(), today=self.today())
        return Outcome(request)

    def find_requests(
        self,
        *statuses: RequestStatus,
        charity: User | None = None,
        donor: User | None = None,
        donation_id: str | None = None,
        query: str = "",
    ) -> list[FoodRequest]:
        """Filter requests (newest first). ``*statuses`` accepts any number of statuses."""
        needle = self._normalize_query(query)
        matches = [
            request
            for request in self._requests.values()
            if (not statuses or request.status in statuses)
            and (charity is None or request.charity == charity)
            and (donor is None or request.snapshot.donor_id == donor.id)
            and (donation_id is None or request.donation_id == donation_id)
            and (
                not needle
                or needle in request.food_name.casefold()
                or needle in request.charity.name.casefold()
                or needle in request.id.casefold()
            )
        ]
        return sorted(matches, key=lambda request: request.created_at, reverse=True)

    # ------------------------------------------------------- time-based rules --

    def synchronize(self) -> int:
        """Apply time-based rules (expiry) everywhere. Returns how many donations changed.

        Called whenever data is loaded, so "today" is always respected without a
        background job. Expiry events are stamped with the moment the food expired
        (midnight after the expiry date), which keeps repeated loads consistent.
        """
        now, today = self.now(), self.today()
        changed = 0
        for donation in self._donations.values():
            before = (donation.status, len(donation.pending_requests))
            at = now
            if donation.is_past_expiry(today) and not donation.expired_manually:
                at = min(now, self._clock.start_of_day(donation.expiry_date + timedelta(days=1)))
            donation.refresh_status(at, today)
            if (donation.status, len(donation.pending_requests)) != before:
                changed += 1
        return changed

    def integrity_problems(self) -> list[str]:
        """Describe any broken invariant (used by tests and by the demo-data seeder)."""
        problems: list[str] = []
        today = self.today()
        for donation in self._donations.values():
            if not 0 <= donation.delivered_quantity <= donation.allocated_quantity:
                problems.append(f"{donation.id}: delivered exceeds allocated")
            if donation.allocated_quantity > donation.quantity:
                problems.append(f"{donation.id}: allocated exceeds the donated quantity")
            if donation.status is not donation.compute_status(today):
                problems.append(f"{donation.id}: stored status is out of date")
            if any(request.donation is not donation for request in donation.requests):
                problems.append(f"{donation.id}: request back-reference mismatch")
        for request in self._requests.values():
            if request.donation is None and request.status is not RequestStatus.REJECTED:
                problems.append(f"{request.id}: only rejected requests may outlive a donation")
            if request.donation is not None and request not in request.donation.requests:
                problems.append(f"{request.id}: missing from its donation")
        return problems

    # ------------------------------------------------------------- helpers ----

    @classmethod
    def _normalize_query(cls, query: str) -> str:
        return " ".join(str(query or "").split()).casefold()[: cls.SEARCH_MAX_LENGTH]
