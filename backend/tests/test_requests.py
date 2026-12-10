"""Food requests: submission, approval, rejection, completion and quantity tracking."""

from __future__ import annotations

from datetime import timedelta

import pytest

from foodbridge.domain import (
    DonationExpiredError,
    DonationManager,
    DonationStatus,
    DuplicateRequestError,
    FoodRequest,
    InsufficientQuantityError,
    InvalidStatusTransitionError,
    PermissionDeniedError,
    RequestStatus,
    ValidationError,
)
from foodbridge.domain.clock import FixedClock
from tests.conftest import Factory


class TestQuantityExample:
    """The example from the project brief, step by step."""

    def test_thirty_meals_minus_ten_minus_fifteen_leaves_five(
        self, make: Factory, manager: DonationManager
    ) -> None:
        admin = make.admin()
        donation = make.donation(quantity=30)
        charity_a, charity_b = make.charity(), make.charity()

        request_a = make.request(donation, charity_a, quantity=10)
        request_b = make.request(donation, charity_b, quantity=15)
        # Pending requests do not reserve food yet.
        assert donation.available_quantity == 30
        assert donation.pending_quantity == 25
        assert donation.status is DonationStatus.AVAILABLE

        manager.approve_request(admin, request_a.id)
        assert donation.available_quantity == 20
        assert donation.status is DonationStatus.PARTIALLY_REQUESTED

        manager.approve_request(admin, request_b.id)
        assert donation.available_quantity == 5
        assert donation.allocated_quantity == 25
        assert donation.status is DonationStatus.PARTIALLY_REQUESTED

    def test_completing_every_allocation_completes_the_donation(
        self, make: Factory, manager: DonationManager
    ) -> None:
        admin = make.admin()
        donation = make.donation(quantity=30)
        first = make.request(donation, quantity=10)
        second = make.request(donation, quantity=20)
        manager.approve_request(admin, first.id)
        manager.approve_request(admin, second.id)
        assert donation.status is DonationStatus.FULLY_REQUESTED
        manager.complete_request(admin, first.id)
        assert donation.status is DonationStatus.FULLY_REQUESTED  # 20 meals still to collect
        manager.complete_request(admin, second.id)
        assert donation.status is DonationStatus.COMPLETED
        assert donation.delivered_quantity == 30


class TestSubmission:
    def test_a_valid_request_is_pending(self, make: Factory) -> None:
        donation = make.donation()
        request = make.request(donation, quantity=12, note="  For tonight's dinner ")
        assert request.status is RequestStatus.PENDING
        assert request.note == "For tonight's dinner"
        assert request.format_quantity() == "12 meals"
        assert request in donation.requests
        assert request.donation is donation

    def test_cannot_request_more_than_is_available(self, make: Factory) -> None:
        donation = make.donation(quantity=30)
        with pytest.raises(InsufficientQuantityError, match="at most 30 meals"):
            make.request(donation, quantity=31)

    def test_cannot_request_more_than_remains_after_approvals(
        self, make: Factory, manager: DonationManager
    ) -> None:
        donation = make.donation(quantity=30)
        manager.approve_request(make.admin(), make.request(donation, quantity=25).id)
        with pytest.raises(InsufficientQuantityError, match="at most 5 meals"):
            make.request(donation, quantity=6)
        assert make.request(donation, quantity=5).quantity == 5

    @pytest.mark.parametrize("quantity", [0, -1, 2.5, "3"])
    def test_quantity_must_be_a_positive_whole_number(
        self, make: Factory, quantity: object
    ) -> None:
        with pytest.raises(ValidationError):
            make.request(make.donation(), quantity=quantity)  # type: ignore[arg-type]

    def test_expired_donations_cannot_be_requested(
        self, make: Factory, manager: DonationManager, clock: FixedClock
    ) -> None:
        donation = make.donation(expiry_date=manager.today())
        clock.advance(days=1)
        manager.synchronize()
        with pytest.raises(DonationExpiredError):
            make.request(donation)

    def test_food_marked_unavailable_cannot_be_requested(
        self, make: Factory, manager: DonationManager
    ) -> None:
        donation = make.donation()
        manager.expire_donation(donation.donor, donation.id, "Already given away")
        with pytest.raises(DonationExpiredError):
            make.request(donation)

    def test_fully_allocated_donations_cannot_be_requested(
        self, make: Factory, manager: DonationManager
    ) -> None:
        donation = make.donation(quantity=10)
        manager.approve_request(make.admin(), make.request(donation, quantity=10).id)
        with pytest.raises(InsufficientQuantityError, match="fully allocated"):
            make.request(donation, quantity=1)

    def test_one_pending_request_per_charity_and_donation(self, make: Factory) -> None:
        donation = make.donation()
        charity = make.charity()
        make.request(donation, charity, quantity=5)
        with pytest.raises(DuplicateRequestError):
            make.request(donation, charity, quantity=5)

    def test_a_charity_may_request_again_after_a_decision(
        self, make: Factory, manager: DonationManager
    ) -> None:
        donation = make.donation()
        charity = make.charity()
        first = make.request(donation, charity, quantity=5)
        manager.approve_request(make.admin(), first.id)
        second = make.request(donation, charity, quantity=5)
        assert second.status is RequestStatus.PENDING

    @pytest.mark.parametrize("role", ["donor", "admin"])
    def test_only_charities_can_request_food(self, make: Factory, role: str) -> None:
        donation = make.donation()
        user = make.donor() if role == "donor" else make.admin()
        with pytest.raises(PermissionDeniedError):
            make.manager.submit_request(user, donation.id, 5)

    def test_note_length_is_limited(self, make: Factory) -> None:
        with pytest.raises(ValidationError):
            make.request(make.donation(), note="x" * 301)


class TestApproval:
    def test_approval_records_who_and_when(self, make: Factory, manager: DonationManager) -> None:
        admin = make.admin(name="Sana Admin")
        request = make.request(make.donation())
        outcome = manager.approve_request(admin, request.id)
        assert outcome.subject is request
        assert request.status is RequestStatus.APPROVED
        assert request.decided_by_id == admin.id
        assert request.decided_at == manager.now()
        assert "Approved by Sana Admin" in request.timeline[-1].message

    def test_double_approval_is_rejected_and_changes_nothing(
        self, make: Factory, manager: DonationManager
    ) -> None:
        admin = make.admin()
        donation = make.donation(quantity=30)
        request = make.request(donation, quantity=10)
        manager.approve_request(admin, request.id)
        with pytest.raises(InvalidStatusTransitionError, match="already been approved"):
            manager.approve_request(admin, request.id)
        assert donation.available_quantity == 20

    def test_only_administrators_can_review(self, make: Factory, manager: DonationManager) -> None:
        donation = make.donation()
        request = make.request(donation)
        for user in (donation.donor, request.charity):
            with pytest.raises(PermissionDeniedError):
                manager.approve_request(user, request.id)
            with pytest.raises(PermissionDeniedError):
                manager.reject_request(user, request.id, "No reason")
        assert request.status is RequestStatus.PENDING

    def test_approval_closes_requests_that_no_longer_fit(
        self, make: Factory, manager: DonationManager
    ) -> None:
        admin = make.admin()
        donation = make.donation(quantity=30)
        big = make.request(donation, quantity=25)
        too_big = make.request(donation, quantity=10)
        fits = make.request(donation, quantity=5)
        outcome = manager.approve_request(admin, big.id)
        assert outcome.auto_closed == (too_big,)
        assert too_big.status is RequestStatus.REJECTED
        assert too_big.closed_automatically
        assert "only 5 meals remained" in too_big.decision_note
        assert fits.status is RequestStatus.PENDING

    def test_approval_rechecks_expiry(
        self, make: Factory, manager: DonationManager, clock: FixedClock
    ) -> None:
        donation = make.donation(expiry_date=manager.today())
        request = make.request(donation)
        clock.advance(days=1)
        manager.synchronize()  # closes the pending request automatically
        assert request.status is RequestStatus.REJECTED
        assert "expired before" in request.decision_note
        with pytest.raises(InvalidStatusTransitionError):
            manager.approve_request(make.admin(), request.id)

    def test_approval_without_synchronize_still_refuses_expired_food(
        self, make: Factory, manager: DonationManager, clock: FixedClock
    ) -> None:
        donation = make.donation(expiry_date=manager.today())
        request = make.request(donation)
        clock.advance(days=1)  # no synchronize(): the domain re-checks at approval time
        with pytest.raises(DonationExpiredError):
            manager.approve_request(make.admin(), request.id)


class TestRejection:
    def test_rejection_keeps_the_stock_and_the_reason(
        self, make: Factory, manager: DonationManager
    ) -> None:
        donation = make.donation(quantity=30)
        request = make.request(donation, quantity=10)
        manager.reject_request(make.admin(), request.id, "  Please confirm a pickup time.  ")
        assert request.status is RequestStatus.REJECTED
        assert request.decision_note == "Please confirm a pickup time."
        assert not request.closed_automatically
        assert donation.available_quantity == 30
        assert donation.status is DonationStatus.AVAILABLE

    def test_rejection_needs_a_reason(self, make: Factory, manager: DonationManager) -> None:
        request = make.request(make.donation())
        with pytest.raises(ValidationError):
            manager.reject_request(make.admin(), request.id, "")

    def test_approved_requests_cannot_be_rejected(
        self, make: Factory, manager: DonationManager
    ) -> None:
        admin = make.admin()
        request = make.request(make.donation())
        manager.approve_request(admin, request.id)
        with pytest.raises(InvalidStatusTransitionError):
            manager.reject_request(admin, request.id, "Changed my mind")

    def test_rejected_requests_cannot_be_approved(
        self, make: Factory, manager: DonationManager
    ) -> None:
        admin = make.admin()
        request = make.request(make.donation())
        manager.reject_request(admin, request.id, "Duplicate request")
        with pytest.raises(InvalidStatusTransitionError, match="rejected"):
            manager.approve_request(admin, request.id)


class TestCompletion:
    def test_only_approved_requests_can_be_completed(
        self, make: Factory, manager: DonationManager
    ) -> None:
        admin = make.admin()
        request = make.request(make.donation())
        with pytest.raises(InvalidStatusTransitionError):
            manager.complete_request(admin, request.id)
        manager.approve_request(admin, request.id)
        manager.complete_request(admin, request.id)
        assert request.status is RequestStatus.COMPLETED
        assert request.completed_at == manager.now()
        with pytest.raises(InvalidStatusTransitionError):
            manager.complete_request(admin, request.id)

    def test_completion_after_expiry_is_allowed_for_approved_food(
        self, make: Factory, manager: DonationManager, clock: FixedClock
    ) -> None:
        admin = make.admin()
        donation = make.donation(quantity=10, expiry_date=manager.today())
        request = make.request(donation, quantity=4)
        manager.approve_request(admin, request.id)
        clock.advance(days=2)
        manager.synchronize()
        assert donation.status is DonationStatus.EXPIRED
        manager.complete_request(admin, request.id)  # collected before it expired
        assert donation.delivered_quantity == 4

    def test_history_is_kept_in_the_timeline(
        self, make: Factory, manager: DonationManager, clock: FixedClock
    ) -> None:
        admin = make.admin()
        request = make.request(make.donation())
        clock.advance(hours=2)
        manager.approve_request(admin, request.id)
        clock.advance(hours=5)
        manager.complete_request(admin, request.id)
        actions = [event.action for event in request.timeline]
        assert actions == ["submitted", "approved", "completed"]
        times = [event.at for event in request.timeline]
        assert times == sorted(times)
        assert times[-1] - times[0] == timedelta(hours=7)


class TestVisibilityAndQueries:
    def test_charities_see_only_their_own_requests(
        self, make: Factory, manager: DonationManager
    ) -> None:
        donation = make.donation()
        mine, other = make.charity(), make.charity()
        request = make.request(donation, mine)
        assert manager.get_request_for(mine, request.id) is request
        with pytest.raises(PermissionDeniedError):
            manager.get_request_for(other, request.id)

    def test_donors_see_requests_for_their_donations_only(
        self, make: Factory, manager: DonationManager
    ) -> None:
        donation = make.donation()
        request = make.request(donation)
        assert manager.get_request_for(donation.donor, request.id) is request
        with pytest.raises(PermissionDeniedError):
            manager.get_request_for(make.donor(), request.id)

    def test_find_requests_filters(self, make: Factory, manager: DonationManager) -> None:
        admin = make.admin()
        donation = make.donation(food_name="Chicken Karahi")
        charity = make.charity(name="Roshni Kitchen")
        pending = make.request(donation, charity, quantity=3)
        approved = make.request(donation, quantity=4)
        manager.approve_request(admin, approved.id)
        assert manager.find_requests(RequestStatus.PENDING) == [pending]
        assert manager.find_requests(charity=charity) == [pending]
        assert manager.find_requests(query="roshni") == [pending]
        assert set(manager.find_requests(query="karahi")) == {pending, approved}
        assert set(manager.find_requests(donor=donation.donor)) == {pending, approved}
        everything: list[FoodRequest] = manager.find_requests()
        assert everything[0].created_at >= everything[-1].created_at

    def test_charity_cannot_open_a_closed_donation_it_never_requested(
        self, make: Factory, manager: DonationManager
    ) -> None:
        donation = make.donation()
        manager.expire_donation(donation.donor, donation.id, "Gone")
        with pytest.raises(PermissionDeniedError):
            manager.get_donation_for(make.charity(), donation.id)
