"""Shared SQLite access for cpu_scheduler.db: connections, schema and migrations.

Every module in ``database/`` opens connections through :func:`connect`; no other
package talks to SQLite. All statements are parameterised.

Schema version (``PRAGMA user_version``):
    0  original layout: simulation history only
    2  accounts: ``users``, ``sessions``, ``app_meta``; ``simulations.user_id`` owner column
    3  ``simulations.params_json``: MLFQ levels and boost, aging interval of a run

Upgrading an existing database that holds runs first writes a consistent copy next to it
(``cpu_scheduler.pre-accounts-<date>.db`` from version 0, ``cpu_scheduler.pre-v3-<date>.db``
from version 2), so nothing saved before the upgrade can be lost.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator

SCHEMA_VERSION = 3

TABLES = """
CREATE TABLE IF NOT EXISTS users (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    display_name     TEXT    NOT NULL,
    email            TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    password_hash    TEXT,               -- NULL for accounts that only use Google sign-in
    recovery_hash    TEXT,               -- one-time recovery code (hashed)
    google_sub       TEXT    UNIQUE,     -- Google account ID when linked
    picture_url      TEXT,
    created_at       TEXT    NOT NULL,
    last_login_at    TEXT,
    failed_attempts  INTEGER NOT NULL DEFAULT 0,
    locked_until     TEXT,
    settings_json    TEXT    NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS sessions (
    token_digest  TEXT    PRIMARY KEY,   -- SHA-256 of the "remember me" token
    user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at    TEXT    NOT NULL,
    expires_at    TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS app_meta (
    key    TEXT PRIMARY KEY,
    value  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS simulations (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at              TEXT    NOT NULL,
    algorithm_key           TEXT    NOT NULL,
    algorithm_name          TEXT    NOT NULL,
    process_count           INTEGER NOT NULL,
    time_quantum            INTEGER NOT NULL,
    context_switch_enabled  INTEGER NOT NULL,
    context_switch_cost     INTEGER NOT NULL,
    priority_order          TEXT    NOT NULL,
    avg_waiting_time        REAL    NOT NULL,
    avg_turnaround_time     REAL    NOT NULL,
    avg_response_time       REAL    NOT NULL,
    cpu_utilization         REAL    NOT NULL,
    throughput              REAL    NOT NULL,
    total_time              INTEGER NOT NULL,
    busy_time               INTEGER NOT NULL,
    idle_time               INTEGER NOT NULL,
    overhead_time           INTEGER NOT NULL,
    context_switches        INTEGER NOT NULL,
    note                    TEXT,
    user_id                 INTEGER REFERENCES users(id) ON DELETE CASCADE,
    params_json             TEXT    NOT NULL DEFAULT '{}'  -- MLFQ / aging settings of the run
);
CREATE TABLE IF NOT EXISTS simulation_processes (
    simulation_id     INTEGER NOT NULL REFERENCES simulations(id) ON DELETE CASCADE,
    position          INTEGER NOT NULL,
    pid               TEXT    NOT NULL,
    name              TEXT    NOT NULL DEFAULT '',
    arrival_time      INTEGER NOT NULL,
    burst_time        INTEGER NOT NULL,
    priority          INTEGER NOT NULL,
    first_start_time  INTEGER NOT NULL,
    completion_time   INTEGER NOT NULL,
    PRIMARY KEY (simulation_id, position)
);
CREATE TABLE IF NOT EXISTS simulation_segments (
    simulation_id  INTEGER NOT NULL REFERENCES simulations(id) ON DELETE CASCADE,
    seq            INTEGER NOT NULL,
    kind           TEXT    NOT NULL,
    start_time     INTEGER NOT NULL,
    end_time       INTEGER NOT NULL,
    pid            TEXT,
    from_pid       TEXT,
    to_pid         TEXT,
    PRIMARY KEY (simulation_id, seq)
);
CREATE INDEX IF NOT EXISTS idx_simulations_created ON simulations(created_at);
CREATE INDEX IF NOT EXISTS idx_simulations_user ON simulations(user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
"""


class StorageError(RuntimeError):
    """The database could not be read or written (message is shown to the user)."""


class CorruptDatabaseError(StorageError):
    """The file exists but is not a usable SQLite database."""


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}  # fixed names only


def _ensure_schema(conn: sqlite3.Connection, db_path: Path) -> None:
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if version >= SCHEMA_VERSION:
        return
    columns = _columns(conn, "simulations")
    before_accounts = bool(columns) and "user_id" not in columns
    backup_name = None
    if columns and conn.execute("SELECT COUNT(*) FROM simulations").fetchone()[0]:
        label = "pre-accounts" if before_accounts else f"pre-v{SCHEMA_VERSION}"
        backup_name = backup_copy(conn, db_path, label).name
    if before_accounts:
        conn.execute("ALTER TABLE simulations ADD COLUMN user_id INTEGER "
                     "REFERENCES users(id) ON DELETE CASCADE")
    if columns and "params_json" not in columns:
        conn.execute("ALTER TABLE simulations ADD COLUMN params_json TEXT NOT NULL "
                     "DEFAULT '{}'")
    conn.executescript(TABLES)
    if backup_name and before_accounts:
        set_meta(conn, "pre_accounts_backup", backup_name)
    conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")  # constant, not user input
    conn.commit()


@contextmanager
def connect(db_path: Path) -> Iterator[sqlite3.Connection]:
    """Open a connection with the current schema; every SQLite error becomes StorageError.

    The schema check is cheap once up to date. If the file is deleted while the app runs,
    the next connection simply recreates an empty, valid database.
    """
    try:
        conn = sqlite3.connect(db_path, timeout=5)
    except sqlite3.Error as exc:
        raise StorageError(f"Cannot open the database: {exc}") from exc
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        _ensure_schema(conn, Path(db_path))
        with conn:  # commits on success, rolls back on error
            yield conn
    except sqlite3.Error as exc:
        if "not a database" in str(exc) or "malformed" in str(exc):
            raise CorruptDatabaseError(
                f"The database '{Path(db_path).name}' is damaged ({exc}).") from exc
        raise StorageError(f"Database error: {exc}") from exc
    finally:
        conn.close()


def backup_copy(conn: sqlite3.Connection, db_path: Path, label: str) -> Path:
    """Write a consistent copy of the open database next to it and return its path."""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = db_path.with_name(f"{db_path.stem}.{label}-{stamp}{db_path.suffix}")
    copy = sqlite3.connect(target)
    try:
        conn.backup(copy)
    finally:
        copy.close()
    return target


def backup_corrupt_file(db_path: str | Path) -> Path:
    """Rename a damaged database out of the way (never deletes it); return the backup path."""
    db_path = Path(db_path)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = db_path.with_name(f"{db_path.stem}.corrupt-{stamp}{db_path.suffix}")
    try:
        db_path.rename(backup)
    except OSError as exc:
        raise StorageError(f"Could not move the damaged database aside: {exc}") from exc
    return backup


def get_meta(conn: sqlite3.Connection, key: str, default: str | None = None) -> str | None:
    row = conn.execute("SELECT value FROM app_meta WHERE key = ?", (key,)).fetchone()
    return row[0] if row else default


def set_meta(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute("INSERT INTO app_meta (key, value) VALUES (?, ?) "
                 "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
