"""Randomized consistency testing.

Hundreds of random actions (valid *and* invalid) are fired at the domain model.
After every single step the business invariants must still hold, and data must
survive a round trip through storage unchanged. The random seed is part of the
test id, so any failure is reproducible.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from datetime import timedelta

import pytest

from foodbridge.domain import (
    DonationManager,
    DonationStatus,
    FoodBridgeError,
    RequestStatus,
)
from foodbridge.domain.clock import FixedClock
from foodbridge.security.passwords import PasswordHasher
from foodbridge.storage import MemoryStorage, SnapshotMapper
from tests.conftest import START, Factory

STEPS = 300


def assert_invariants(manager: DonationManager) -> None:
    assert manager.integrity_problems() == []
    today = manager.today()
    for donation in manager.all_donations:
        held = sum(r.quantity for r in donation.requests if r.status.holds_stock)
        assert donation.allocated_quantity == held
        assert 0 <= donation.available_quantity == donation.quantity - held
        if donation.status is DonationStatus.COMPLETED:
            assert donation.delivered_quantity == donation.quantity
        if donation.status is DonationStatus.FULLY_REQUESTED:
            assert donation.available_quantity == 0
        if donation.is_expired(today) or donation.available_quantity == 0:
            assert donation.pending_requests == []
        for pending in donation.pending_requests:
            assert pending.quantity <= donation.available_quantity
        waiting = [r.charity_id for r in donation.pending_requests]
        assert len(waiting) == len(set(waiting))  # one pending request per charity
        times = [event.at for event in donation.timeline]
        assert times == sorted(times)


class RandomPlatform:
    """A small world that performs random actions, ignoring rejected ones."""

    def __init__(self, seed: int, hasher: PasswordHasher) -> None:
        self.random = random.Random(seed)
        self.clock = FixedClock(START)
        self.manager = DonationManager(self.clock)
        make = Factory(self.manager, hasher)
        self.make = make
        self.admin = make.admin()
        self.donors = [make.donor() for _ in range(3)]
        self.charities = [make.charity() for _ in range(4)]
        self.accepted = 0
        self.refused = 0

    def _donation_id(self) -> str:
        donations = self.manager.all_donations
        return self.random.choice(donations).id if donations else "DON-NONE"

    def _request_id(self) -> str:
        requests = self.manager.all_requests
        return self.random.choice(requests).id if requests else "REQ-NONE"

    def create(self) -> None:
        today = self.manager.today()
        self.make.donation(
            self.random.choice(self.donors),
            quantity=self.random.randint(-2, 40),
            expiry_date=today + timedelta(days=self.random.randint(-1, 4)),
        )

    def request(self) -> None:
        self.manager.submit_request(
            self.random.choice(self.charities), self._donation_id(), self.random.randint(0, 25)
        )

    def approve(self) -> None:
        self.manager.approve_request(self.admin, self._request_id())

    def reject(self) -> None:
        self.manager.reject_request(self.admin, self._request_id(), "Random rejection")

    def complete(self) -> None:
        self.manager.complete_request(self.admin, self._request_id())

    def edit(self) -> None:
        donation = self.manager.get_donation(self._donation_id())
        self.manager.update_donation(
            self.random.choice([donation.donor, self.random.choice(self.donors)]),
            donation.id,
            quantity=self.random.randint(1, 40),
        )

    def delete(self) -> None:
        donation = self.manager.get_donation(self._donation_id())
        actor = self.random.choice([self.admin, donation.donor, self.donors[0]])
        self.manager.delete_donation(actor, donation.id)

    def expire(self) -> None:
        donation = self.manager.get_donation(self._donation_id())
        self.manager.expire_donation(donation.donor, donation.id, "Random expiry")

    def pass_time(self) -> None:
        self.clock.advance(hours=self.random.randint(1, 20))
        self.manager.synchronize()

    def step(self) -> None:
        actions: list[tuple[Callable[[], None], int]] = [
            (self.create, 14),
            (self.request, 30),
            (self.approve, 20),
            (self.reject, 7),
            (self.complete, 12),
            (self.edit, 5),
            (self.delete, 3),
            (self.expire, 3),
            (self.pass_time, 6),
        ]
        chosen = self.random.choices(
            [action for action, _ in actions], weights=[weight for _, weight in actions]
        )[0]
        self.manager.synchronize()
        try:
            chosen()
            self.accepted += 1
        except FoodBridgeError:
            self.refused += 1  # business rules saying "no" is expected


@pytest.mark.parametrize("seed", range(12))
def test_invariants_hold_under_random_operations(seed: int, hasher: PasswordHasher) -> None:
    platform = RandomPlatform(seed, hasher)
    for _ in range(STEPS):
        platform.step()
        assert_invariants(platform.manager)
    assert platform.accepted > 50  # the run really exercised the system
    assert platform.refused > 20  # ...including plenty of invalid attempts
    assert any(r.status is RequestStatus.COMPLETED for r in platform.manager.all_requests)


@pytest.mark.parametrize("seed", range(100, 104))
def test_saving_and_reloading_never_changes_anything(seed: int, hasher: PasswordHasher) -> None:
    platform = RandomPlatform(seed, hasher)
    mapper = SnapshotMapper()
    storage = MemoryStorage()
    for index in range(STEPS):
        platform.step()
        if index % 25:
            continue
        with storage.session() as session:
            session.save(mapper.to_snapshot(platform.manager))
        reloaded = mapper.to_manager(storage.read(), platform.clock)
        reloaded.synchronize()
        platform.manager.synchronize()
        assert_invariants(reloaded)
        before = {d.id: d.to_record() for d in platform.manager.all_donations}
        assert {d.id: d.to_record() for d in reloaded.all_donations} == before
        requests = {r.id: r.to_record() for r in platform.manager.all_requests}
        assert {r.id: r.to_record() for r in reloaded.all_requests} == requests
