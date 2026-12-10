"""Persistence: JSON file, in-memory and PostgreSQL backends behave identically."""

from __future__ import annotations

import json
import threading
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest

from foodbridge.domain import DonationManager, DonationStatus, RequestStatus, ValidationError
from foodbridge.domain.clock import FixedClock
from foodbridge.domain.exceptions import StorageError
from foodbridge.security.passwords import PasswordHasher
from foodbridge.services.unit_of_work import UnitOfWork
from foodbridge.storage import JsonFileStorage, MemoryStorage, SnapshotMapper
from foodbridge.storage.base import StorageBackend, empty_snapshot
from tests.conftest import Factory


def populate(make: Factory) -> DonationManager:
    """A small but complete object graph: every request status and a deleted donation."""
    manager = make.manager
    admin = make.admin()
    donation = make.donation(quantity=30)
    approved = make.request(donation, quantity=10, note="Dinner")
    completed = make.request(donation, quantity=5)
    rejected = make.request(donation, quantity=3)
    make.request(donation, quantity=2)  # stays pending
    manager.approve_request(admin, approved.id)
    manager.approve_request(admin, completed.id)
    manager.complete_request(admin, completed.id)
    manager.reject_request(admin, rejected.id, "Not this time")

    gone = make.donation(food_name="Day-old Bread", category="bakery", unit="items", quantity=12)
    orphan = make.request(gone, quantity=4)
    manager.reject_request(admin, orphan.id, "Collection impossible")
    manager.delete_donation(gone.donor, gone.id)
    return manager


@pytest.fixture(params=["json", "memory", pytest.param("postgres", marks=pytest.mark.postgres)])
def storage(request: pytest.FixtureRequest, tmp_path: Path) -> StorageBackend:
    if request.param == "json":
        return JsonFileStorage(tmp_path / "data" / "foodbridge.json")
    if request.param == "memory":
        return MemoryStorage()
    backend: StorageBackend = request.getfixturevalue("postgres_storage")
    return backend


class TestEveryBackend:
    def test_new_storage_is_empty(self, storage: StorageBackend) -> None:
        storage.initialize()
        assert storage.is_empty()
        assert storage.read() == empty_snapshot()

    def test_round_trip_preserves_the_whole_object_graph(
        self, storage: StorageBackend, make: Factory, clock: FixedClock
    ) -> None:
        mapper = SnapshotMapper()
        original = mapper.to_snapshot(populate(make))
        with storage.session() as session:
            session.load()
            session.save(original)

        loaded = mapper.to_manager(storage.read(), clock)
        assert loaded.integrity_problems() == []
        reloaded = mapper.to_snapshot(loaded)
        expected = json.loads(json.dumps(original))
        for collection in ("users", "donations", "requests"):
            by_id = {record["id"]: record for record in reloaded[collection]}
            assert by_id == {record["id"]: record for record in expected[collection]}
        statuses = sorted(r.status.value for r in loaded.all_requests)
        assert statuses == ["approved", "completed", "pending", "rejected", "rejected"]

    def test_object_references_are_rebuilt(
        self, storage: StorageBackend, make: Factory, clock: FixedClock
    ) -> None:
        mapper = SnapshotMapper()
        with storage.session() as session:
            session.load()
            session.save(mapper.to_snapshot(populate(make)))
        loaded = mapper.to_manager(storage.read(), clock)
        donation = loaded.all_donations[0]
        for request in donation.requests:
            assert request.donation is donation  # the same object, not a copy
            assert loaded.get_user(request.charity_id) is request.charity
        orphan = next(r for r in loaded.all_requests if r.donation is None)
        assert orphan.food_name == "Day-old Bread"

    def test_failed_unit_of_work_saves_nothing(
        self, storage: StorageBackend, make: Factory, clock: FixedClock, hasher: PasswordHasher
    ) -> None:
        uow = UnitOfWork(storage, clock)
        with uow.write() as manager:
            Factory(manager, hasher).donor(email="kept@example.com")

        def add_then_fail() -> None:
            with uow.write() as manager:
                factory = Factory(manager, hasher)
                factory.donor(email="lost@example.com")
                factory.donation(quantity=-1)  # fails after the donor was added in memory

        with pytest.raises(ValidationError):
            add_then_fail()
        with uow.read() as manager:
            assert [user.email for user in manager.all_users] == ["kept@example.com"]

    def test_deleted_records_are_removed(
        self, storage: StorageBackend, clock: FixedClock, hasher: PasswordHasher
    ) -> None:
        uow = UnitOfWork(storage, clock)
        with uow.write() as manager:
            donation = Factory(manager, hasher).donation()
        with uow.write() as manager:
            manager.delete_donation(manager.get_donation(donation.id).donor, donation.id)
        assert storage.read()["donations"] == []

    def test_expiry_is_applied_when_data_is_loaded(
        self, storage: StorageBackend, clock: FixedClock, hasher: PasswordHasher
    ) -> None:
        uow = UnitOfWork(storage, clock)
        with uow.write() as manager:
            donation = Factory(manager, hasher).donation(expiry_date=clock.today())
        clock.advance(days=1)
        with uow.read() as manager:
            assert manager.get_donation(donation.id).status is DonationStatus.EXPIRED
        # Reading never writes: the stored status changes with the next write.
        assert storage.read()["donations"][0]["status"] == "available"

    def test_concurrent_writers_never_lose_updates(
        self, storage: StorageBackend, clock: FixedClock, hasher: PasswordHasher
    ) -> None:
        uow = UnitOfWork(storage, clock)
        with uow.write() as manager:
            factory = Factory(manager, hasher)
            donation = factory.donation(quantity=40)
            charities = [factory.charity() for _ in range(8)]
        errors: list[BaseException] = []

        def request_food(charity_id: str) -> None:
            try:
                with uow.write() as manager:
                    manager.submit_request(manager.get_user(charity_id), donation.id, 5)
            except BaseException as exc:  # pragma: no cover - reported below
                errors.append(exc)

        threads = [threading.Thread(target=request_food, args=(c.id,)) for c in charities]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        assert errors == []
        with uow.read() as manager:
            assert len(manager.all_requests) == 8
            assert {r.status for r in manager.all_requests} == {RequestStatus.PENDING}


class TestJsonFile:
    def test_writes_are_atomic_and_leave_no_temp_files(self, tmp_path: Path, make: Factory) -> None:
        storage = JsonFileStorage(tmp_path / "foodbridge.json")
        with storage.session() as session:
            session.load()
            session.save(SnapshotMapper().to_snapshot(populate(make)))
        assert [p.name for p in tmp_path.iterdir()] == ["foodbridge.json"]
        data = json.loads((tmp_path / "foodbridge.json").read_text(encoding="utf-8"))
        assert data["schema_version"] == 1

    def test_corrupted_file_gives_a_helpful_error(self, tmp_path: Path) -> None:
        path = tmp_path / "foodbridge.json"
        path.write_text("{ not json", encoding="utf-8")
        with pytest.raises(StorageError, match="seed --reset"):
            JsonFileStorage(path).read()

    @pytest.mark.parametrize(
        "content",
        [
            [],
            {"schema_version": 99},
            {"users": "everyone"},
            {"users": [1, 2, 3]},
        ],
    )
    def test_unexpected_shapes_are_rejected(self, tmp_path: Path, content: Any) -> None:
        path = tmp_path / "foodbridge.json"
        path.write_text(json.dumps(content), encoding="utf-8")
        with pytest.raises(StorageError):
            JsonFileStorage(path).read()


class TestMapperValidation:
    def test_broken_references_are_reported(self, make: Factory, clock: FixedClock) -> None:
        snapshot = SnapshotMapper().to_snapshot(populate(make))
        snapshot["donations"][0]["donor_id"] = "DNR-MISSING"
        with pytest.raises(StorageError, match="unknown donor"):
            SnapshotMapper().to_manager(snapshot, clock)

    def test_invalid_records_name_the_culprit(self, make: Factory, clock: FixedClock) -> None:
        snapshot = SnapshotMapper().to_snapshot(populate(make))
        snapshot["donations"][0]["quantity"] = -3
        donation_id = snapshot["donations"][0]["id"]
        with pytest.raises(StorageError, match=donation_id):
            SnapshotMapper().to_manager(snapshot, clock)

    def test_missing_fields_are_reported(self, make: Factory, clock: FixedClock) -> None:
        snapshot = SnapshotMapper().to_snapshot(populate(make))
        del snapshot["users"][0]["email"]
        with pytest.raises(StorageError):
            SnapshotMapper().to_manager(snapshot, clock)

    def test_requests_load_in_arrival_order(self, make: Factory, clock: FixedClock) -> None:
        snapshot = SnapshotMapper().to_snapshot(populate(make))
        snapshot["requests"].reverse()
        loaded = SnapshotMapper().to_manager(snapshot, clock)
        donation = loaded.all_donations[0]
        times = [request.created_at for request in donation.requests]
        assert times == sorted(times)


@pytest.mark.postgres
class TestPostgres:
    def test_tables_are_created_once(self, postgres_storage: Any) -> None:
        postgres_storage.initialize()
        postgres_storage.initialize()  # idempotent
        assert postgres_storage.is_empty()

    def test_description_never_reveals_the_password(self, postgres_url: str) -> None:
        from foodbridge.storage.postgres_storage import PostgresStorage

        url = "postgresql://foodbridge:s3cret-pass@db.example.com:5432/foodbridge"
        text = PostgresStorage(url).describe()
        assert "s3cret" not in text
        assert "db.example.com" in text

    def test_unreachable_database_raises_storage_error(self) -> None:
        from foodbridge.storage.postgres_storage import PostgresStorage

        storage = PostgresStorage("postgresql://nobody:nothing@127.0.0.1:1/none", connect_timeout=2)
        with pytest.raises(StorageError, match="Cannot connect"):
            storage.read()

    def test_only_changed_rows_are_written(
        self, postgres_storage: Any, postgres_url: str, clock: FixedClock, hasher: PasswordHasher
    ) -> None:
        import psycopg

        uow = UnitOfWork(postgres_storage, clock)
        with uow.write() as manager:
            factory = Factory(manager, hasher)
            donation = factory.donation()
            factory.donation(food_name="Naan", category="bakery", unit="items")
        with psycopg.connect(postgres_url) as conn:
            before = dict(conn.execute("SELECT id, updated_at FROM fb_donations").fetchall())

        clock.advance(minutes=5)
        with uow.write() as manager:
            manager.update_donation(
                manager.get_donation(donation.id).donor, donation.id, quantity=12
            )
        with psycopg.connect(postgres_url) as conn:
            after = dict(conn.execute("SELECT id, updated_at FROM fb_donations").fetchall())
        changed = {key for key in after if after[key] != before[key]}
        assert changed == {donation.id}

    def test_full_reload_matches_after_many_writes(
        self, postgres_storage: Any, clock: FixedClock, hasher: PasswordHasher
    ) -> None:
        uow = UnitOfWork(postgres_storage, clock)
        with uow.write() as manager:
            factory = Factory(manager, hasher)
            admin = factory.admin()
            donation = factory.donation(quantity=30)
            first = factory.request(donation, quantity=10)
            second = factory.request(donation, quantity=15)
        for request_id in (first.id, second.id):
            with uow.write() as manager:
                manager.approve_request(manager.get_user(admin.id), request_id)
        clock.advance(days=1, hours=1)
        with uow.read() as manager:
            loaded = manager.get_donation(donation.id)
            assert loaded.available_quantity == 5
            assert loaded.status is DonationStatus.PARTIALLY_REQUESTED
            assert manager.integrity_problems() == []
        assert clock.now() - timedelta(days=1) > donation.created_at
