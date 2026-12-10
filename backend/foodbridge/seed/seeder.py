"""Demo-data seeder.

The demo data is not written into storage directly. :class:`DemoSeeder` *replays*
a realistic history -- sign-ups, listings, requests, approvals, handovers,
expiries -- through the real ``DonationManager`` while moving a ``FixedClock``
forward. Every record therefore satisfies the same business rules as data
entered through the website, and an impossible scenario fails loudly.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, tzinfo
from functools import partial
from pathlib import Path
from typing import Any, ClassVar

from foodbridge.domain.clock import FixedClock, utc_now
from foodbridge.domain.enums import Role
from foodbridge.domain.exceptions import FoodBridgeError, StorageError
from foodbridge.domain.manager import DonationManager
from foodbridge.domain.request import FoodRequest
from foodbridge.domain.users import Administrator, PasswordHashing, User
from foodbridge.domain.values import ContactInfo
from foodbridge.storage.base import StorageBackend
from foodbridge.storage.mapper import SnapshotMapper

DATASET_PATH = Path(__file__).with_name("demo_data.json")


@dataclass(frozen=True, slots=True)
class DemoAccount:
    role: Role
    name: str
    email: str
    password: str


@dataclass(frozen=True, slots=True)
class SeedSummary:
    seeded: bool
    users: int = 0
    donations: int = 0
    requests: int = 0


@dataclass(frozen=True, slots=True)
class _Step:
    at: datetime
    order: int
    run: Callable[[], None]


class DemoSeeder:
    """Builds the demonstration dataset and writes it to a storage backend."""

    _DONOR_FIELDS: ClassVar[tuple[str, ...]] = ("donor_type",)

    def __init__(
        self,
        storage: StorageBackend,
        hasher: PasswordHashing,
        timezone: tzinfo,
        dataset_path: Path = DATASET_PATH,
    ) -> None:
        self._storage = storage
        self._hasher = hasher
        self._timezone = timezone
        self._dataset_path = dataset_path
        self._dataset: dict[str, Any] | None = None

    # ------------------------------------------------------------- dataset --

    @property
    def dataset(self) -> dict[str, Any]:
        if self._dataset is None:
            try:
                self._dataset = json.loads(self._dataset_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise StorageError(f"Cannot read the demo dataset: {exc}") from exc
        return self._dataset

    def demo_accounts(self) -> list[DemoAccount]:
        """The accounts offered on the sign-in page in demo mode (one per role)."""
        data = self.dataset
        admin = data["administrator"]
        donor = data["donors"][0]
        charity = data["charities"][0]
        password = data["demo_password"]
        return [
            DemoAccount(Role.DONOR, donor["name"], donor["email"], password),
            DemoAccount(Role.CHARITY, charity["name"], charity["email"], password),
            DemoAccount(Role.ADMINISTRATOR, admin["name"], admin["email"], admin["password"]),
        ]

    def demo_emails(self) -> frozenset[str]:
        data = self.dataset
        emails = {data["administrator"]["email"]}
        emails.update(account["email"] for account in data["donors"] + data["charities"])
        return frozenset(email.lower() for email in emails)

    # ------------------------------------------------------------- seeding --

    def seed(self, *, reset: bool = False, now: datetime | None = None) -> SeedSummary:
        """Write the demo data. Without ``reset``, an existing (non-empty) store is left alone."""
        with self._storage.session() as session:
            if session.load()["users"] and not reset:
                return SeedSummary(seeded=False)
            manager = self.build(now)
            session.save(SnapshotMapper().to_snapshot(manager))
        return SeedSummary(
            seeded=True,
            users=len(manager.all_users),
            donations=len(manager.all_donations),
            requests=len(manager.all_requests),
        )

    def build(self, now: datetime | None = None) -> DonationManager:
        """Replay the dataset and return the resulting object graph."""
        reference = now or utc_now()
        clock = FixedClock(reference, self._timezone)
        manager = DonationManager(clock)
        today = clock.today()
        steps = self._plan(manager, reference, today)
        for step in sorted(steps, key=lambda s: (s.at, s.order)):
            clock.set(step.at)
            manager.synchronize()
            try:
                step.run()
            except FoodBridgeError as exc:
                raise StorageError(
                    f"Demo data step at {step.at.isoformat()} failed: {exc}"
                ) from exc
        clock.set(reference)
        manager.synchronize()
        problems = manager.integrity_problems()
        if problems:
            raise StorageError("Demo data is inconsistent: " + "; ".join(problems))
        return manager

    # ------------------------------------------------------------- planning --

    def _plan(self, manager: DonationManager, reference: datetime, today: date) -> list[_Step]:
        data = self.dataset
        steps: list[_Step] = []
        users: dict[str, User] = {}
        created: dict[tuple[str, int], FoodRequest] = {}
        donation_ids: dict[str, str] = {}
        counter = iter(range(1_000_000))

        def at(spec: Any) -> datetime:
            return self._moment(spec, reference, today)

        def add(spec: Any, action: Callable[[], None]) -> None:
            steps.append(_Step(at(spec), next(counter), action))

        # functools.partial freezes each step's arguments now; the step itself runs later.
        admin_spec = data["administrator"]
        add(admin_spec["joined"], partial(self._add_admin, manager, admin_spec, users))
        for role, group in ((Role.DONOR, "donors"), (Role.CHARITY, "charities")):
            for spec in data[group]:
                add(spec["joined"], partial(self._add_member, manager, role, spec, data, users))

        for donation_spec in data["donations"]:
            key = donation_spec["key"]
            add(
                donation_spec["listed"],
                partial(self._list_donation, manager, donation_spec, users, donation_ids, today),
            )
            for index, request_spec in enumerate(donation_spec.get("requests", [])):
                ref = (key, index)
                add(
                    request_spec["at"],
                    partial(self._submit, manager, request_spec, ref, users, donation_ids, created),
                )
                for action in ("approve", "complete"):
                    if action in request_spec:
                        add(
                            request_spec[action],
                            partial(self._review, manager, action, ref, created, users),
                        )
                if "reject" in request_spec:
                    rejection = request_spec["reject"]
                    add(
                        rejection["at"],
                        partial(
                            self._review,
                            manager,
                            "reject",
                            ref,
                            created,
                            users,
                            rejection["reason"],
                        ),
                    )
            if "expire" in donation_spec:
                expire = donation_spec["expire"]
                add(
                    expire["at"],
                    partial(
                        self._expire, manager, donation_spec, expire["reason"], users, donation_ids
                    ),
                )
        return steps

    def _moment(self, spec: Any, reference: datetime, today: date) -> datetime:
        """``[days, "HH:MM"]`` in local time, or ``{"hours_ago": n}`` before the reference."""
        if isinstance(spec, Mapping):
            return reference - timedelta(hours=float(spec["hours_ago"]))
        days, clock_time = spec
        local = datetime.combine(
            today + timedelta(days=int(days)), time.fromisoformat(clock_time), tzinfo=self._timezone
        )
        moment = local.astimezone(reference.tzinfo)
        if moment >= reference:
            raise StorageError(f"Demo data time {spec} lies in the future.")
        return moment

    # -------------------------------------------------------------- actions --

    def _add_admin(
        self, manager: DonationManager, spec: Mapping[str, Any], users: dict[str, User]
    ) -> None:
        User.validate_password_strength(spec["password"])
        admin = Administrator(
            spec["name"],
            spec["email"],
            self._hasher.hash(spec["password"]),
            ContactInfo(phone=spec.get("phone", ""), city=spec.get("city", "")),
            entity_id=spec["id"],
            created_at=manager.now(),
        )
        manager.add_user(admin)
        users["admin"] = admin

    def _add_member(
        self,
        manager: DonationManager,
        role: Role,
        spec: Mapping[str, Any],
        data: Mapping[str, Any],
        users: dict[str, User],
    ) -> None:
        user_cls = User.class_for_role(role)
        password = data["demo_password"]
        user_cls.validate_password_strength(password)
        profile = {name: spec[name] for name in user_cls.PROFILE_FIELDS if name in spec}
        user = user_cls(
            spec["name"],
            spec["email"],
            self._hasher.hash(password),
            ContactInfo(phone=spec["phone"], city=spec["city"], address=spec.get("address", "")),
            entity_id=spec["id"],
            created_at=manager.now(),
            **profile,
        )
        manager.add_user(user)
        users[spec["key"]] = user

    def _list_donation(
        self,
        manager: DonationManager,
        spec: Mapping[str, Any],
        users: dict[str, User],
        donation_ids: dict[str, str],
        today: date,
    ) -> None:
        donation = manager.create_donation(
            users[spec["donor"]],
            food_name=spec["food_name"],
            category=spec["category"],
            unit=spec["unit"],
            quantity=int(spec["quantity"]),
            donation_date=today + timedelta(days=int(spec["donation_date"])),
            expiry_date=today + timedelta(days=int(spec["expiry_date"])),
            description=spec.get("description", ""),
            pickup_address=spec.get("pickup_address", ""),
        )
        donation_ids[spec["key"]] = donation.id

    @staticmethod
    def _submit(
        manager: DonationManager,
        spec: Mapping[str, Any],
        ref: tuple[str, int],
        users: Mapping[str, User],
        donation_ids: Mapping[str, str],
        created: dict[tuple[str, int], FoodRequest],
    ) -> None:
        created[ref] = manager.submit_request(
            users[spec["charity"]],
            donation_ids[ref[0]],
            int(spec["quantity"]),
            spec.get("note", ""),
        )

    @staticmethod
    def _review(
        manager: DonationManager,
        action: str,
        ref: tuple[str, int],
        created: Mapping[tuple[str, int], FoodRequest],
        users: Mapping[str, User],
        reason: str = "",
    ) -> None:
        admin = users["admin"]
        request_id = created[ref].id
        if action == "approve":
            manager.approve_request(admin, request_id)
        elif action == "complete":
            manager.complete_request(admin, request_id)
        else:
            manager.reject_request(admin, request_id, reason)

    @staticmethod
    def _expire(
        manager: DonationManager,
        spec: Mapping[str, Any],
        reason: str,
        users: Mapping[str, User],
        donation_ids: Mapping[str, str],
    ) -> None:
        manager.expire_donation(users[spec["donor"]], donation_ids[spec["key"]], reason)
