"""PostgreSQL storage for the deployed web application.

Each collection is a table of JSON documents (``id`` + ``doc JSONB``), so the
records are exactly the ones the local JSON file contains -- the proposal's JSON
data model is preserved, but stored durably with real transactions.

Concurrency: every write session takes a transaction-scoped *advisory lock*
(``pg_advisory_xact_lock``). Two serverless instances approving requests at the
same moment are therefore processed one after the other, and the second one sees
the first one's result (for example "already approved").

Saving is incremental: only records that were added, changed or removed since
the session loaded them are written.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from types import MappingProxyType
from typing import Any, ClassVar

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict
from psycopg.types.json import Jsonb

from foodbridge.domain.exceptions import ConfigurationError, StorageError
from foodbridge.storage.base import (
    COLLECTIONS,
    SCHEMA_VERSION,
    Snapshot,
    StorageBackend,
    StorageSession,
    empty_snapshot,
    validate_snapshot,
)

Indexed = dict[str, dict[str, dict[str, Any]]]


def _index(snapshot: Snapshot) -> Indexed:
    return {name: {record["id"]: record for record in snapshot[name]} for name in COLLECTIONS}


class PostgresStorage(StorageBackend):
    name = "postgres"

    TABLES: ClassVar[Mapping[str, str]] = MappingProxyType(
        {"users": "fb_users", "donations": "fb_donations", "requests": "fb_requests"}
    )
    LOCK_KEY: ClassVar[int] = 7_342_001  # shared advisory-lock id for all FoodBridge writers

    def __init__(self, dsn: str, *, connect_timeout: int = 10) -> None:
        if not dsn:
            raise ConfigurationError("DATABASE_URL is required for PostgreSQL storage.")
        self._dsn = dsn
        self._connect_timeout = connect_timeout
        self._initialized = False

    def _connect(self) -> psycopg.Connection[Any]:
        try:
            return psycopg.connect(
                self._dsn,
                autocommit=True,  # transactions are opened explicitly with conn.transaction()
                connect_timeout=self._connect_timeout,
                application_name="foodbridge",
            )
        except psycopg.Error as exc:
            raise StorageError(
                "Cannot connect to the database. "
                "Check DATABASE_URL and that the server is reachable."
            ) from exc

    def initialize(self) -> None:
        if self._initialized:
            return
        try:
            with self._connect() as conn, conn.transaction():
                conn.execute("SELECT pg_advisory_xact_lock(%s)", (self.LOCK_KEY,))
                for table in self.TABLES.values():
                    conn.execute(
                        sql.SQL(
                            "CREATE TABLE IF NOT EXISTS {} ("
                            " id TEXT PRIMARY KEY,"
                            " doc JSONB NOT NULL,"
                            " updated_at TIMESTAMPTZ NOT NULL DEFAULT now())"
                        ).format(sql.Identifier(table))
                    )
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS fb_meta"
                    " (key TEXT PRIMARY KEY, value JSONB NOT NULL)"
                )
                conn.execute(
                    "INSERT INTO fb_meta (key, value) VALUES ('schema_version', %s) "
                    "ON CONFLICT (key) DO NOTHING",
                    (Jsonb(SCHEMA_VERSION),),
                )
        except psycopg.Error as exc:
            raise StorageError("Cannot prepare the database tables.") from exc
        self._initialized = True

    def read(self) -> Snapshot:
        self.initialize()
        try:
            with self._connect() as conn:
                # One REPEATABLE READ transaction gives a consistent view of all tables.
                conn.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
                conn.read_only = True
                with conn.transaction():
                    return self._load(conn)
        except psycopg.Error as exc:
            raise StorageError("Cannot read data from the database.") from exc

    @contextmanager
    def session(self) -> Iterator[StorageSession]:
        self.initialize()
        with self._connect() as conn:
            try:
                with conn.transaction():
                    conn.execute("SELECT pg_advisory_xact_lock(%s)", (self.LOCK_KEY,))
                    yield _PostgresSession(self, conn)
            except psycopg.Error as exc:
                raise StorageError(
                    "The database could not save the change. Please try again."
                ) from exc

    def describe(self) -> str:
        try:
            info = conninfo_to_dict(self._dsn)
        except psycopg.Error:
            return "PostgreSQL database"
        host = info.get("host") or "localhost"
        return f"PostgreSQL database '{info.get('dbname', '')}' on {host}"

    def _load(self, conn: psycopg.Connection[Any]) -> Snapshot:
        snapshot = empty_snapshot()
        for collection, table in self.TABLES.items():
            rows = conn.execute(
                sql.SQL("SELECT doc FROM {} ORDER BY id").format(sql.Identifier(table))
            ).fetchall()
            snapshot[collection] = [row[0] for row in rows]
        return validate_snapshot(snapshot)


class _PostgresSession(StorageSession):
    def __init__(self, storage: PostgresStorage, conn: psycopg.Connection[Any]) -> None:
        self._storage = storage
        self._conn = conn
        self._loaded: Indexed | None = None

    def load(self) -> Snapshot:
        snapshot = self._storage._load(self._conn)
        self._loaded = _index(snapshot)
        return snapshot

    def save(self, snapshot: Snapshot) -> None:
        snapshot = validate_snapshot(snapshot)
        before = (
            self._loaded if self._loaded is not None else _index(self._storage._load(self._conn))
        )
        after = _index(snapshot)
        for collection, table in self._storage.TABLES.items():
            identifier = sql.Identifier(table)
            removed = [
                record_id for record_id in before[collection] if record_id not in after[collection]
            ]
            changed = [
                record
                for record_id, record in after[collection].items()
                if before[collection].get(record_id) != record
            ]
            if removed:
                self._conn.execute(
                    sql.SQL("DELETE FROM {} WHERE id = ANY(%s)").format(identifier), (removed,)
                )
            if changed:
                with self._conn.cursor() as cursor:
                    cursor.executemany(
                        sql.SQL(
                            "INSERT INTO {} (id, doc, updated_at) VALUES (%s, %s, now()) "
                            "ON CONFLICT (id) DO UPDATE SET doc = EXCLUDED.doc, updated_at = now()"
                        ).format(identifier),
                        [(record["id"], Jsonb(record)) for record in changed],
                    )
        self._loaded = after
