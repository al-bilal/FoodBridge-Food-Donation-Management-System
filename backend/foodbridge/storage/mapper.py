"""Data Mapper: converts between stored records and the in-memory object graph.

Records store *ids* (``"donor_id": "DNR-1A2B3C4D"``); objects hold *references*
(``donation.donor`` is the actual ``Donor`` object). The mapper resolves ids to
objects when loading and turns objects back into records when saving, so domain
classes never need to know how or where they are stored.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from functools import partial
from typing import Any, TypeVar

from foodbridge.domain.clock import Clock
from foodbridge.domain.donation import FoodDonation
from foodbridge.domain.exceptions import FoodBridgeError, StorageError
from foodbridge.domain.manager import DonationManager
from foodbridge.domain.request import FoodRequest
from foodbridge.domain.users import Charity, Donor, User
from foodbridge.storage.base import SCHEMA_VERSION, Snapshot

T = TypeVar("T")


class SnapshotMapper:
    """Builds a :class:`DonationManager` from a snapshot, and back."""

    def to_manager(self, snapshot: Snapshot, clock: Clock) -> DonationManager:
        users: dict[str, User] = {}
        for record in self._oldest_first(snapshot["users"]):
            user = self._build(partial(User.from_record, record), "user", record)
            users[user.id] = user

        donations: dict[str, FoodDonation] = {}
        for record in self._oldest_first(snapshot["donations"]):
            donor = users.get(str(record.get("donor_id")))
            if not isinstance(donor, Donor):
                raise StorageError(
                    f"Stored donation {record.get('id')} refers to an unknown donor."
                )
            donation = self._build(
                partial(FoodDonation.from_record, record, donor), "donation", record
            )
            donations[donation.id] = donation

        requests: list[FoodRequest] = []
        # Oldest first, so each donation lists its requests in the order they arrived.
        for record in self._oldest_first(snapshot["requests"]):
            charity = users.get(str(record.get("charity_id")))
            if not isinstance(charity, Charity):
                raise StorageError(
                    f"Stored request {record.get('id')} refers to an unknown charity."
                )
            linked = donations.get(str(record.get("donation_id")))  # None if deleted
            requests.append(
                self._build(
                    partial(FoodRequest.from_record, record, donation=linked, charity=charity),
                    "request",
                    record,
                )
            )

        return DonationManager(
            clock, users=users.values(), donations=donations.values(), requests=requests
        )

    def to_snapshot(self, manager: DonationManager) -> Snapshot:
        return {
            "schema_version": SCHEMA_VERSION,
            "users": [user.to_record() for user in manager.all_users],
            "donations": [donation.to_record() for donation in manager.all_donations],
            "requests": [request.to_record() for request in manager.all_requests],
        }

    @staticmethod
    def _oldest_first(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Load in creation order, whatever order the storage returned the rows in."""
        return sorted(records, key=lambda record: str(record.get("created_at", "")))

    @staticmethod
    def _build(factory: Callable[[], T], kind: str, record: Mapping[str, Any]) -> T:
        """Run ``factory`` and turn any data problem into a clear StorageError."""
        try:
            return factory()
        except (KeyError, TypeError, ValueError, FoodBridgeError) as exc:
            raise StorageError(f"Stored {kind} {record.get('id', '?')} is invalid: {exc}") from exc
