"""A guided, runnable tour of the object-oriented design: ``foodbridge showcase``.

Each section prints a heading, runs real domain code and shows the result, so the
concepts listed in docs/OOP_CONCEPTS.md can be seen working rather than only read
about. Nothing is saved: the tour builds its own in-memory DonationManager.
"""

from __future__ import annotations

import gc
import weakref
from datetime import UTC, datetime, timedelta

from foodbridge.domain import (
    Administrator,
    ConflictError,
    DonationManager,
    DonationStatus,
    Donor,
    FoodBridgeError,
    FoodDonation,
    FoodRequest,
    FoodUnit,
    InsufficientQuantityError,
    Permission,
    ReportGenerator,
    Role,
    User,
    ValidationError,
)
from foodbridge.domain.base import Entity, TimelineMixin
from foodbridge.domain.clock import FixedClock
from foodbridge.security.passwords import PasswordHasher

_step = 0


def section(title: str) -> None:
    global _step
    _step += 1
    print(f"\n{_step:>2}. {title}\n    {'-' * len(title)}")


def show(label: str, value: object) -> None:
    print(f"    {label:<50} {value}")


def run() -> None:
    clock = FixedClock(datetime(2026, 3, 2, 9, 0, tzinfo=UTC))
    hasher = PasswordHasher(iterations=1_000)  # fast for the tour; the app uses 600,000
    manager = DonationManager(clock)
    today = clock.today()

    print("FoodBridge - object-oriented programming tour")
    print("=============================================")

    section("Classes, objects, __init__ and self")
    donor = manager.register_user(
        Role.DONOR,
        name="Green Bowl Restaurant",
        email="  Kitchen@GreenBowl.example ",
        password="Tour1234",
        hasher=hasher,
        phone="+92 42 1111 2222",
        city="Lahore",
        donor_type="restaurant",
    )
    show("manager.register_user(...) returned", repr(donor))
    show("str(donor) uses the overridden describe()", str(donor))
    show("email was normalised inside __init__", donor.email)

    section("Encapsulation: public, protected and private attributes")
    show("public property donor.name", donor.name)
    show("protected attribute donor._email", donor._email)
    show("private hash is name-mangled", "_User__password_hash" in vars(donor))
    show("hasattr(donor, '__password_hash')", hasattr(donor, "__password_hash"))
    try:
        donor.name = " "
    except ValidationError as error:
        show("the @name.setter validates", f"ValidationError: {error.message}")

    section("Class variables, class constants and the class registry")
    show("FoodDonation.MAX_QUANTITY (class constant)", FoodDonation.MAX_QUANTITY)
    show("Donor.ID_PREFIX overrides Entity.ID_PREFIX", f"{Donor.ID_PREFIX} vs {Entity.ID_PREFIX}")
    show("User._registry, filled by __init_subclass__", sorted(r.value for r in User._registry))
    show("User.class_for_role('charity')", User.class_for_role("charity").__name__)

    section("Static methods and class methods")
    show("User.normalize_email(' A@B.example ')", User.normalize_email(" A@B.example "))
    show("FoodDonation.validate_quantity(12)", repr(FoodDonation.validate_quantity(12)))
    show("FoodRequest.generate_id() uses cls.ID_PREFIX", FoodRequest.generate_id()[:4] + "...")

    section("Inheritance: single, hierarchical, multilevel, multiple (hybrid)")
    show("single:       Donor -> User", Donor.__bases__[0].__name__)
    show(
        "hierarchical: User's subclasses",
        sorted(cls.__name__ for cls in User.__subclasses__()),
    )
    show(
        "multilevel:   Donor -> User -> Entity", " -> ".join(c.__name__ for c in Donor.__mro__[:3])
    )
    show("multiple:     FoodDonation bases", [base.__name__ for base in FoodDonation.__bases__])
    show(
        "MRO used by super() in FoodDonation",
        " -> ".join(c.__name__ for c in FoodDonation.__mro__[:-1]),
    )
    show("issubclass(FoodDonation, TimelineMixin)", issubclass(FoodDonation, TimelineMixin))

    section("Abstract classes cannot be instantiated")
    try:
        Entity()  # type: ignore[abstract]
    except TypeError as error:
        show("Entity()", f"TypeError: {str(error)[:60]}...")

    section("Composition: objects built from other objects")
    charity_a = manager.register_user(
        Role.CHARITY,
        name="Hope Kitchen",
        email="hope@example.org",
        password="Tour1234",
        hasher=hasher,
        phone="+92 42 3333 4444",
        city="Lahore",
        registration_number="PK-LHR-1001",
    )
    charity_b = manager.register_user(
        Role.CHARITY,
        name="Little Stars Home",
        email="stars@example.org",
        password="Tour1234",
        hasher=hasher,
        phone="+92 42 5555 6666",
        city="Lahore",
        registration_number="PK-LHR-1002",
    )
    admin = manager.create_administrator(
        name="Tour Admin", email="admin@example.org", password="Tour1234", hasher=hasher
    )
    donation = manager.create_donation(
        donor,
        food_name="Vegetable Pulao",
        category="prepared_meals",
        unit="meals",
        quantity=30,
        donation_date=today,
        expiry_date=today + timedelta(days=1),
    )
    show("donation.food (a FoodItem value object)", donation.food)
    show("donor.contact (a ContactInfo value object)", donor.contact)
    show("donation.donor is donor (same object)", donation.donor is donor)

    section("The quantity example: 30 meals, 10 + 15 approved")
    first = manager.submit_request(charity_a, donation.id, 10, "Dinner for our kitchen")
    second = manager.submit_request(charity_b, donation.id, 15, "Dinner for 15 children")
    show("before approval", f"{donation.status.label}, {donation.available_quantity} available")
    manager.approve_request(admin, first.id)
    manager.approve_request(admin, second.id)
    show("after both approvals", f"{donation.status.label}, {donation.available_quantity} left")
    show(
        "formatted by FoodUnit.format_amount()",
        FoodUnit.MEALS.format_amount(donation.available_quantity),
    )

    section("Custom exceptions and an exception hierarchy")
    try:
        manager.submit_request(charity_a, donation.id, 6)
    except ConflictError as error:  # catches the more specific subclass too
        show(type(error).__name__, error.message)
        show("is it an InsufficientQuantityError?", isinstance(error, InsufficientQuantityError))
    try:
        manager.approve_request(admin, first.id)
    except FoodBridgeError as error:
        show(f"approving twice -> {type(error).__name__}", error.message)
    try:
        manager.approve_request(donor, second.id)
    except FoodBridgeError as error:
        show(f"donor approving -> {type(error).__name__}", error.message)

    section("Polymorphism: one call, a different dashboard per class")
    reports = ReportGenerator(manager)
    for user in (donor, charity_a, admin):
        dashboard = reports.dashboard_for(user)  # calls user.build_dashboard(reports)
        show(f"{type(user).__name__}.build_dashboard()", type(dashboard).__name__)
    show("Administrator.can(REVIEW_REQUESTS)", admin.can(Permission.REVIEW_REQUESTS))
    show("Donor.can(REVIEW_REQUESTS)", donor.can(Permission.REVIEW_REQUESTS))

    section("Identity (is) versus equality (==)")
    copy = User.from_record(donor.to_record())  # what loading from storage produces
    show("copy == donor (same id, same class)", copy == donor)
    show("copy is donor (different objects)", copy is donor)
    show("len({donor, copy}) (equal objects hash alike)", len({donor, copy}))

    section("Collections and lambdas")
    show("permissions are a frozenset", type(donor.permissions).__name__)
    show("timeline is an immutable tuple", type(donation.timeline).__name__)
    show("sort keys are lambdas in a dict", sorted(DonationManager.DONATION_SORTS))
    by_quantity = sorted(manager.all_requests, key=lambda request: request.quantity, reverse=True)
    show("requests sorted by a lambda key", [r.quantity for r in by_quantity])

    section("*args and default arguments")
    show("find_donations() - no statuses = all", len(manager.find_donations()))
    show(
        "find_donations(AVAILABLE, PARTIALLY_REQUESTED)",
        len(manager.find_donations(DonationStatus.AVAILABLE, DonationStatus.PARTIALLY_REQUESTED)),
    )
    show("users(Role.CHARITY) - *roles", [user.name for user in manager.users(Role.CHARITY)])

    section("__new__: enum members carry a value and a label")
    show("DonationStatus.PARTIALLY_REQUESTED.value", DonationStatus.PARTIALLY_REQUESTED.value)
    show("DonationStatus.PARTIALLY_REQUESTED.label", DonationStatus.PARTIALLY_REQUESTED.label)
    stored_value: str = "donor"  # e.g. read back from JSON
    show("Role.DONOR == 'donor' (members are strings)", stored_value == Role.DONOR)
    show("isinstance(Role.DONOR, str)", isinstance(Role.DONOR, str))

    section("Object lifecycle and garbage collection")
    temporary = Administrator("Temporary", "temp@example.org", hasher.hash("Temp1234"))
    watcher = weakref.ref(temporary)
    show("weak reference alive while referenced", watcher() is not None)
    del temporary
    gc.collect()
    show("after `del` + gc.collect()", "collected" if watcher() is None else "still alive")

    section("Time moves on: expiry is applied automatically")
    clock.advance(days=2)
    manager.synchronize()
    show("two days later the donation is", donation.status.label)
    show(
        "approved requests keep their reservation", f"{donation.allocated_quantity} meals allocated"
    )
    show("integrity check", manager.integrity_problems() or "no problems")
    print("\nTour complete. See docs/OOP_CONCEPTS.md for where each concept lives in the code.")


if __name__ == "__main__":  # pragma: no cover
    run()
