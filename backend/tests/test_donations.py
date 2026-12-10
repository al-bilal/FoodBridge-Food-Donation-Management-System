"""Donations: validation, ownership, editing, deletion, expiry, search and filtering."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from foodbridge.domain import (
    DonationLockedError,
    DonationManager,
    DonationStatus,
    FoodCategory,
    FoodDonation,
    FoodUnit,
    InvalidStatusTransitionError,
    NotFoundError,
    PermissionDeniedError,
    ValidationError,
)
from foodbridge.domain.clock import FixedClock
from tests.conftest import Factory


class TestCreation:
    def test_a_valid_donation_starts_available(self, make: Factory, today: date) -> None:
        donation = make.donation(food_name="  Chicken   Biryani ", quantity=50)
        assert donation.food_name == "Chicken Biryani"
        assert donation.category is FoodCategory.PREPARED_MEALS
        assert donation.unit is FoodUnit.MEALS
        assert donation.status is DonationStatus.AVAILABLE
        assert donation.available_quantity == 50
        assert donation.timeline[0].action == "created"

    @pytest.mark.parametrize("quantity", [0, -5, 10_001])
    def test_quantity_must_be_within_limits(self, make: Factory, quantity: int) -> None:
        with pytest.raises(ValidationError) as error:
            make.donation(quantity=quantity)
        assert error.value.field == "quantity"

    @pytest.mark.parametrize("quantity", [2.5, "10", True, None])
    def test_quantity_must_be_a_whole_number(self, make: Factory, quantity: object) -> None:
        with pytest.raises(ValidationError, match="whole number"):
            make.donation(quantity=quantity)

    def test_donation_date_cannot_be_in_the_past(self, make: Factory, today: date) -> None:
        with pytest.raises(ValidationError) as error:
            make.donation(donation_date=today - timedelta(days=1))
        assert error.value.field == "donation_date"

    def test_donation_date_cannot_be_far_in_the_future(self, make: Factory, today: date) -> None:
        with pytest.raises(ValidationError, match="30 days"):
            make.donation(
                donation_date=today + timedelta(days=31), expiry_date=today + timedelta(days=40)
            )

    def test_expiry_cannot_precede_the_donation_date(self, make: Factory, today: date) -> None:
        with pytest.raises(ValidationError, match="cannot be earlier"):
            make.donation(
                donation_date=today + timedelta(days=3), expiry_date=today + timedelta(days=2)
            )

    def test_expiry_cannot_be_in_the_past(self, make: Factory, today: date) -> None:
        with pytest.raises(ValidationError) as error:
            make.donation(expiry_date=today - timedelta(days=1))
        assert error.value.field == "expiry_date"

    def test_shelf_life_is_limited_to_a_year(self, make: Factory, today: date) -> None:
        with pytest.raises(ValidationError, match="365 days"):
            make.donation(expiry_date=today + timedelta(days=366))

    def test_food_expiring_today_can_still_be_listed(self, make: Factory, today: date) -> None:
        assert make.donation(expiry_date=today).accepts_requests(today)

    @pytest.mark.parametrize(
        ("field", "value"),
        [("food_name", ""), ("food_name", "x"), ("category", "toys"), ("unit", "tonnes")],
    )
    def test_invalid_food_details_are_rejected(self, make: Factory, field: str, value: str) -> None:
        with pytest.raises(ValidationError) as error:
            make.donation(**{field: value})
        assert error.value.field == field

    def test_description_length_is_limited(self, make: Factory) -> None:
        with pytest.raises(ValidationError):
            make.donation(description="x" * 501)

    def test_only_donors_can_create_donations(self, make: Factory, today: date) -> None:
        with pytest.raises(PermissionDeniedError):
            make.manager.create_donation(
                make.charity(),  # type: ignore[arg-type]
                food_name="Rice",
                category="grains_pulses",
                unit="kg",
                quantity=5,
                donation_date=today,
                expiry_date=today,
            )

    def test_units_format_quantities_naturally(self) -> None:
        assert FoodUnit.MEALS.format_amount(1) == "1 meal"
        assert FoodUnit.MEALS.format_amount(30) == "30 meals"
        assert FoodUnit.KILOGRAMS.format_amount(1) == "1 kg"
        assert FoodUnit.LITRES.format_amount(2_500) == "2,500 litres"


class TestEditing:
    def test_owner_can_edit_an_unrequested_donation(
        self, make: Factory, manager: DonationManager
    ) -> None:
        donation = make.donation()
        manager.update_donation(donation.donor, donation.id, quantity=40, food_name="Rice Pulao")
        assert (donation.quantity, donation.food_name) == (40, "Rice Pulao")
        assert donation.timeline[-1].action == "updated"

    def test_another_donor_cannot_edit(self, make: Factory, manager: DonationManager) -> None:
        donation = make.donation()
        with pytest.raises(PermissionDeniedError):
            manager.update_donation(make.donor(), donation.id, quantity=1)
        assert donation.quantity == 30

    def test_administrators_cannot_rewrite_a_donors_listing(
        self, make: Factory, manager: DonationManager
    ) -> None:
        donation = make.donation()
        with pytest.raises(PermissionDeniedError):
            manager.update_donation(make.admin(), donation.id, quantity=1)

    def test_editing_is_locked_once_requested(
        self, make: Factory, manager: DonationManager
    ) -> None:
        donation = make.donation()
        make.request(donation)
        assert not donation.can_edit(manager.today())
        with pytest.raises(DonationLockedError):
            manager.update_donation(donation.donor, donation.id, quantity=100)

    def test_invalid_edit_changes_nothing(self, make: Factory, manager: DonationManager) -> None:
        donation = make.donation()
        with pytest.raises(ValidationError):
            manager.update_donation(donation.donor, donation.id, quantity=50, food_name="")
        assert (donation.quantity, donation.food_name) == (30, "Vegetable Pulao")

    def test_saving_without_changes_records_nothing(
        self, make: Factory, manager: DonationManager
    ) -> None:
        donation = make.donation()
        events = len(donation.timeline)
        manager.update_donation(donation.donor, donation.id, quantity=30)
        assert len(donation.timeline) == events

    def test_expired_donations_cannot_be_edited(
        self, make: Factory, manager: DonationManager, clock: FixedClock
    ) -> None:
        donation = make.donation(expiry_date=manager.today())
        clock.advance(days=1)
        manager.synchronize()
        with pytest.raises(DonationLockedError, match="Expired"):
            manager.update_donation(donation.donor, donation.id, quantity=5)


class TestDeletion:
    def test_owner_can_delete_an_unrequested_donation(
        self, make: Factory, manager: DonationManager
    ) -> None:
        donation = make.donation()
        manager.delete_donation(donation.donor, donation.id)
        with pytest.raises(NotFoundError):
            manager.get_donation(donation.id)

    def test_another_donor_cannot_delete(self, make: Factory, manager: DonationManager) -> None:
        donation = make.donation()
        with pytest.raises(PermissionDeniedError):
            manager.delete_donation(make.donor(), donation.id)
        assert manager.get_donation(donation.id) is donation

    def test_charities_cannot_delete(self, make: Factory, manager: DonationManager) -> None:
        donation = make.donation()
        with pytest.raises(PermissionDeniedError):
            manager.delete_donation(make.charity(), donation.id)

    def test_administrators_can_remove_invalid_listings(
        self, make: Factory, manager: DonationManager
    ) -> None:
        donation = make.donation()
        manager.delete_donation(make.admin(), donation.id)
        assert donation not in manager.all_donations

    def test_requested_donations_cannot_be_deleted(
        self, make: Factory, manager: DonationManager
    ) -> None:
        donation = make.donation()
        make.request(donation)
        with pytest.raises(DonationLockedError, match="Mark it as expired"):
            manager.delete_donation(donation.donor, donation.id)

    def test_rejected_requests_keep_their_history_after_deletion(
        self, make: Factory, manager: DonationManager
    ) -> None:
        donation = make.donation(food_name="Bread Loaves")
        request = make.request(donation)
        manager.reject_request(make.admin(), request.id, "Not needed any more")
        manager.delete_donation(donation.donor, donation.id)
        assert request.donation is None
        assert request.food_name == "Bread Loaves"  # kept in the snapshot
        assert request.snapshot.donor_name == donation.donor.name
        assert manager.integrity_problems() == []

    def test_unknown_donation_is_not_found(self, make: Factory, manager: DonationManager) -> None:
        with pytest.raises(NotFoundError, match="DON-NOPE"):
            manager.delete_donation(make.donor(), "DON-NOPE")


class TestExpiry:
    def test_food_expires_the_day_after_its_expiry_date(
        self, make: Factory, manager: DonationManager, clock: FixedClock
    ) -> None:
        donation = make.donation(expiry_date=manager.today() + timedelta(days=1))
        clock.advance(days=1)
        manager.synchronize()
        assert donation.status is DonationStatus.AVAILABLE  # still usable on its expiry date
        clock.advance(days=1)
        assert manager.synchronize() == 1
        assert donation.status is DonationStatus.EXPIRED
        assert not donation.accepts_requests(manager.today())

    def test_expiry_is_logged_at_midnight_after_the_expiry_date(
        self, make: Factory, manager: DonationManager, clock: FixedClock
    ) -> None:
        donation = make.donation(expiry_date=manager.today())
        clock.advance(days=3)
        manager.synchronize()
        event = donation.timeline[-1]
        assert event.action == "status_changed"
        assert event.at == clock.start_of_day(donation.expiry_date + timedelta(days=1))
        assert manager.synchronize() == 0  # idempotent

    def test_donor_can_mark_food_as_no_longer_available(
        self, make: Factory, manager: DonationManager
    ) -> None:
        donation = make.donation()
        pending = make.request(donation)
        outcome = manager.expire_donation(donation.donor, donation.id, "Fridge failed overnight")
        assert donation.status is DonationStatus.EXPIRED
        assert donation.expired_manually
        assert donation.expiry_note == "Fridge failed overnight"
        assert outcome.auto_closed == (pending,)
        assert "no longer available" in pending.decision_note

    def test_marking_expired_needs_a_reason(self, make: Factory, manager: DonationManager) -> None:
        donation = make.donation()
        with pytest.raises(ValidationError):
            manager.expire_donation(donation.donor, donation.id, " ")

    def test_cannot_mark_expired_twice(self, make: Factory, manager: DonationManager) -> None:
        donation = make.donation()
        manager.expire_donation(donation.donor, donation.id, "Spoiled")
        with pytest.raises(InvalidStatusTransitionError, match="already expired"):
            manager.expire_donation(donation.donor, donation.id, "Spoiled again")

    def test_fully_allocated_food_cannot_be_expired(
        self, make: Factory, manager: DonationManager
    ) -> None:
        donation = make.donation(quantity=10)
        manager.approve_request(make.admin(), make.request(donation, quantity=10).id)
        with pytest.raises(InvalidStatusTransitionError, match="nothing left"):
            manager.expire_donation(donation.donor, donation.id, "Spoiled")

    def test_administrator_can_expire_any_donation(
        self, make: Factory, manager: DonationManager
    ) -> None:
        donation = make.donation()
        manager.expire_donation(make.admin(), donation.id, "Reported as unsafe")
        assert donation.status is DonationStatus.EXPIRED

    def test_another_donor_cannot_expire(self, make: Factory, manager: DonationManager) -> None:
        donation = make.donation()
        with pytest.raises(PermissionDeniedError):
            manager.expire_donation(make.donor(), donation.id, "Not mine")


class TestSearchAndFilter:
    @pytest.fixture
    def catalogue(self, make: Factory, today: date) -> dict[str, FoodDonation]:
        donor = make.donor()
        return {
            "pulao": make.donation(donor, food_name="Vegetable Pulao", quantity=30),
            "naan": make.donation(
                donor,
                food_name="Whole Wheat Naan",
                category="bakery",
                unit="items",
                quantity=120,
                expiry_date=today,
            ),
            "apples": make.donation(
                donor,
                food_name="Apples",
                category="fresh_produce",
                unit="kg",
                quantity=40,
                expiry_date=today + timedelta(days=5),
            ),
        }

    def test_search_is_case_insensitive_and_partial(
        self, manager: DonationManager, catalogue: dict[str, FoodDonation]
    ) -> None:
        assert manager.find_donations(query="PULAO") == [catalogue["pulao"]]
        assert manager.find_donations(query="  wheat  ") == [catalogue["naan"]]
        assert manager.find_donations(query="nothing like this") == []

    def test_filter_by_category(
        self, manager: DonationManager, catalogue: dict[str, FoodDonation]
    ) -> None:
        assert manager.find_donations(category="bakery") == [catalogue["naan"]]
        assert manager.find_donations(category=FoodCategory.FRESH_PRODUCE) == [catalogue["apples"]]

    def test_unknown_category_filter_is_a_validation_error(
        self, manager: DonationManager, catalogue: dict[str, FoodDonation]
    ) -> None:
        with pytest.raises(ValidationError):
            manager.find_donations(category="toys")

    def test_sort_orders(
        self, manager: DonationManager, catalogue: dict[str, FoodDonation]
    ) -> None:
        by_expiry = manager.find_donations(sort="expiry")
        assert by_expiry[0] is catalogue["naan"]
        by_quantity = manager.find_donations(sort="quantity")
        assert [d.quantity for d in by_quantity] == [120, 40, 30]
        by_name = manager.find_donations(sort="name")
        assert [d.food_name for d in by_name] == ["Apples", "Vegetable Pulao", "Whole Wheat Naan"]
        with pytest.raises(ValidationError):
            manager.find_donations(sort="random")

    def test_filter_by_status_with_varargs(
        self, make: Factory, manager: DonationManager, catalogue: dict[str, FoodDonation]
    ) -> None:
        make.manager.approve_request(make.admin(), make.request(catalogue["apples"], quantity=5).id)
        partial = manager.find_donations(DonationStatus.PARTIALLY_REQUESTED)
        assert partial == [catalogue["apples"]]
        both = manager.find_donations(DonationStatus.AVAILABLE, DonationStatus.PARTIALLY_REQUESTED)
        assert len(both) == 3

    def test_browse_only_shows_requestable_food(
        self,
        make: Factory,
        manager: DonationManager,
        clock: FixedClock,
        catalogue: dict[str, FoodDonation],
    ) -> None:
        manager.expire_donation(catalogue["pulao"].donor, catalogue["pulao"].id, "Spoiled")
        clock.advance(days=1)  # the naan expired yesterday
        manager.synchronize()
        assert manager.browse_donations() == [catalogue["apples"]]

    def test_search_input_is_trimmed_to_a_safe_length(
        self, manager: DonationManager, catalogue: dict[str, FoodDonation]
    ) -> None:
        assert manager.find_donations(query="pulao" + " " * 5_000 + "x" * 5_000) == []
