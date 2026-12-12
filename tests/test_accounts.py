"""Accounts: password hashing, validation, sign-up / sign-in / lockout, sessions,
recovery, per-user settings and history isolation, and the database upgrade."""
import sqlite3
from datetime import datetime, timedelta

import pytest

from auth.passwords import (generate_recovery_code, hash_secret, normalize_recovery_code,
                            token_digest, verify_secret)
from auth.validation import (AccountError, first_name, initials, validate_display_name,
                             validate_email, validate_new_password)
from core.scheduler import run_algorithm
from database.accounts import LOCKOUT_MINUTES, MAX_FAILED_ATTEMPTS, AccountStore
from database.history import ALL, HistoryError, SimulationHistory
from tests.helpers import CLASSIC

PASSWORD = "correct horse 1"


class Clock:
    def __init__(self):
        self.now = datetime(2026, 12, 11, 10, 0, 0)

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def store(tmp_path, clock):
    return AccountStore(tmp_path / "acc.db", now=clock)


@pytest.fixture
def alice(store):
    user, code = store.sign_up("Alice Khan", "Alice@Example.com", PASSWORD, PASSWORD)
    return user, code


# ---------------------------------------------------------------- hashing
def test_hash_and_verify():
    stored = hash_secret(PASSWORD)
    assert stored.startswith("scrypt$") and PASSWORD not in stored
    assert verify_secret(PASSWORD, stored)
    assert not verify_secret("wrong password", stored)
    assert hash_secret(PASSWORD) != stored  # random salt


def test_verify_handles_unknown_and_malformed_hashes():
    assert not verify_secret(PASSWORD, None)  # dummy work, still False
    assert not verify_secret(PASSWORD, "not-a-hash")
    assert not verify_secret(PASSWORD, "md5$1$2$3$aa$bb")


def test_recovery_code_format_and_normalisation():
    code = generate_recovery_code()
    groups = code.split("-")
    assert len(groups) == 4 and all(len(g) == 5 for g in groups)
    assert not set(code) & set("01OI")
    assert normalize_recovery_code(f" {code.lower()} ") == code.replace("-", "")


def test_token_digest_is_stable_and_not_the_token():
    assert token_digest("abc") == token_digest("abc") != "abc"
    assert len(token_digest("abc")) == 64


# ---------------------------------------------------------------- validation
@pytest.mark.parametrize("email", ["a@b.co", "first.last+tag@uni.edu.pk", " MIXED@Case.Com "])
def test_valid_emails(email):
    assert validate_email(email) == email.strip().lower()


@pytest.mark.parametrize("email", ["", "plain", "a@b", "a@@b.com", "a b@c.com", "a@b..com"])
def test_invalid_emails(email):
    with pytest.raises(AccountError) as info:
        validate_email(email)
    assert info.value.field == "email"


def test_name_rules():
    assert validate_display_name("  Ahmed   Ali ") == "Ahmed Ali"
    for bad in ("", "   ", "x" * 41, "<b>Bob</b>"):
        with pytest.raises(AccountError):
            validate_display_name(bad)
    assert first_name("Ahmed Ali Khan") == "Ahmed" and initials("Ahmed Ali Khan") == "AK"
    assert initials("Zara") == "Z"


def test_password_rules():
    validate_new_password("12345678", "12345678")
    with pytest.raises(AccountError, match="at least 8"):
        validate_new_password("1234567", "1234567")
    with pytest.raises(AccountError, match="only spaces"):
        validate_new_password(" " * 9, " " * 9)
    with pytest.raises(AccountError, match="do not match") as info:
        validate_new_password("12345678", "12345679")
    assert info.value.field == "confirm"


# ---------------------------------------------------------------- sign up / sign in
def test_sign_up_stores_only_hashes(store, alice, tmp_path):
    user, code = alice
    assert user.email == "alice@example.com" and user.first_name == "Alice"
    assert user.has_password and not user.google_linked and user.last_login_at is None
    with sqlite3.connect(tmp_path / "acc.db") as conn:
        row = conn.execute("SELECT * FROM users").fetchone()
    stored = " ".join(str(v) for v in row)
    assert PASSWORD not in stored and code not in stored and code.replace("-", "") not in stored


def test_duplicate_email_is_rejected_case_insensitively(store, alice):
    with pytest.raises(AccountError, match="already exists"):
        store.sign_up("Other", "ALICE@example.com", PASSWORD, PASSWORD)


def test_sign_in(store, alice, clock):
    clock.now += timedelta(hours=1)
    user = store.sign_in(" alice@EXAMPLE.com ", PASSWORD)
    assert user.id == alice[0].id
    assert user.last_login_at == "2026-12-11T10:00:00"  # previous sign-in (from sign-up)


def test_wrong_password_and_unknown_email_give_the_same_message(store, alice):
    with pytest.raises(AccountError) as wrong:
        store.sign_in("alice@example.com", "nope nope")
    with pytest.raises(AccountError) as unknown:
        store.sign_in("nobody@example.com", "nope nope")
    assert str(wrong.value) == str(unknown.value) == "Incorrect e-mail or password."


def test_lockout_after_repeated_failures(store, alice, clock):
    for _ in range(MAX_FAILED_ATTEMPTS - 1):
        with pytest.raises(AccountError, match="Incorrect"):
            store.sign_in("alice@example.com", "wrong pass")
    with pytest.raises(AccountError, match="Too many failed attempts"):
        store.sign_in("alice@example.com", "wrong pass")
    with pytest.raises(AccountError, match="Try again in 5 minutes"):
        store.sign_in("alice@example.com", PASSWORD)  # even the right password is refused
    clock.now += timedelta(minutes=LOCKOUT_MINUTES, seconds=1)
    assert store.sign_in("alice@example.com", PASSWORD).id == alice[0].id


def test_successful_sign_in_resets_the_failure_count(store, alice):
    for _ in range(MAX_FAILED_ATTEMPTS - 1):
        with pytest.raises(AccountError):
            store.sign_in("alice@example.com", "wrong pass")
    store.sign_in("alice@example.com", PASSWORD)
    with pytest.raises(AccountError, match="Incorrect"):  # counting starts again from zero
        store.sign_in("alice@example.com", "wrong pass")


# ---------------------------------------------------------------- remember me
def test_sessions(store, alice, clock, tmp_path):
    token = store.create_session(alice[0].id, days=30)
    assert store.user_for_session(token).id == alice[0].id
    with sqlite3.connect(tmp_path / "acc.db") as conn:
        digests = [r[0] for r in conn.execute("SELECT token_digest FROM sessions")]
    assert digests == [token_digest(token)]  # the token itself is never stored
    assert store.user_for_session("forged-token") is None
    store.end_session(token)
    assert store.user_for_session(token) is None


def test_expired_session_is_rejected(store, alice, clock):
    token = store.create_session(alice[0].id, days=30)
    clock.now += timedelta(days=31)
    assert store.user_for_session(token) is None


# ---------------------------------------------------------------- passwords
def test_change_password(store, alice):
    uid = alice[0].id
    with pytest.raises(AccountError) as info:
        store.change_password(uid, "wrong current", "new password 2", "new password 2")
    assert info.value.field == "current"
    store.change_password(uid, PASSWORD, "new password 2", "new password 2")
    with pytest.raises(AccountError):
        store.sign_in("alice@example.com", PASSWORD)
    assert store.sign_in("alice@example.com", "new password 2").id == uid


def test_reset_password_with_recovery_code(store, alice):
    user, code = alice
    token = store.create_session(user.id)
    with pytest.raises(AccountError, match="recovery code is not correct"):
        store.reset_password("alice@example.com", "AAAAA-BBBBB-CCCCC-DDDDD", "brand new 1",
                             "brand new 1")
    new_code = store.reset_password("alice@example.com", code.lower().replace("-", " "),
                                    "brand new 1", "brand new 1")
    assert new_code != code
    assert store.sign_in("alice@example.com", "brand new 1").id == user.id
    assert store.user_for_session(token) is None  # remembered sign-ins were ended
    with pytest.raises(AccountError):  # the old code was single-use
        store.reset_password("alice@example.com", code, "another one 1", "another one 1")
    store.reset_password("alice@example.com", new_code, "another one 1", "another one 1")


# ---------------------------------------------------------------- settings
def test_per_user_settings(store, alice, tmp_path):
    uid = alice[0].id
    assert store.load_settings(uid) == {}
    store.save_settings(uid, {"theme": "light", "time_quantum": 4})
    assert store.load_settings(uid) == {"theme": "light", "time_quantum": 4}
    with sqlite3.connect(tmp_path / "acc.db") as conn:
        conn.execute("UPDATE users SET settings_json = 'not json'")
    assert store.load_settings(uid) == {}


# ---------------------------------------------------------------- per-user history
def test_history_is_private_to_each_account(tmp_path):
    db = tmp_path / "h.db"
    accounts = AccountStore(db)
    a, _ = accounts.sign_up("Alice", "a@example.com", PASSWORD, PASSWORD)
    b, _ = accounts.sign_up("Bob", "b@example.com", PASSWORD, PASSWORD)
    history = SimulationHistory(db)
    result = run_algorithm("fcfs", CLASSIC)
    run_a = history.save(result, owner=a.id)
    run_b = history.save(result, owner=b.id)
    assert [e.id for e in history.list_entries(owner=a.id)] == [run_a]
    assert history.count(owner=b.id) == 1 and history.count() == 2
    with pytest.raises(HistoryError):
        history.load(run_a, owner=b.id)  # Bob cannot open Alice's run
    assert not history.delete(run_a, owner=b.id)  # ...or delete it
    assert history.clear(owner=a.id) == 1
    assert history.count(owner=ALL) == 1 and history.load(run_b, owner=b.id)


# ---------------------------------------------------------------- upgrade
OLD_SCHEMA = """
CREATE TABLE simulations (
    id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, algorithm_key TEXT NOT NULL,
    algorithm_name TEXT NOT NULL, process_count INTEGER NOT NULL, time_quantum INTEGER NOT NULL,
    context_switch_enabled INTEGER NOT NULL, context_switch_cost INTEGER NOT NULL,
    priority_order TEXT NOT NULL, avg_waiting_time REAL NOT NULL,
    avg_turnaround_time REAL NOT NULL, avg_response_time REAL NOT NULL,
    cpu_utilization REAL NOT NULL, throughput REAL NOT NULL, total_time INTEGER NOT NULL,
    busy_time INTEGER NOT NULL, idle_time INTEGER NOT NULL, overhead_time INTEGER NOT NULL,
    context_switches INTEGER NOT NULL, note TEXT);
CREATE TABLE simulation_processes (simulation_id INTEGER NOT NULL, position INTEGER NOT NULL,
    pid TEXT NOT NULL, name TEXT NOT NULL DEFAULT '', arrival_time INTEGER NOT NULL,
    burst_time INTEGER NOT NULL, priority INTEGER NOT NULL, first_start_time INTEGER NOT NULL,
    completion_time INTEGER NOT NULL, PRIMARY KEY (simulation_id, position));
CREATE TABLE simulation_segments (simulation_id INTEGER NOT NULL, seq INTEGER NOT NULL,
    kind TEXT NOT NULL, start_time INTEGER NOT NULL, end_time INTEGER NOT NULL, pid TEXT,
    from_pid TEXT, to_pid TEXT, PRIMARY KEY (simulation_id, seq));
INSERT INTO simulations VALUES (1, '2026-12-01T09:00:00', 'fcfs', 'First Come First Serve', 1,
    2, 0, 1, 'lower_is_higher', 0, 5, 0, 100, 0.2, 5, 5, 0, 0, 0, NULL);
INSERT INTO simulation_processes VALUES (1, 0, 'P1', '', 0, 5, 0, 0, 5);
INSERT INTO simulation_segments VALUES (1, 0, 'process', 0, 5, 'P1', NULL, NULL);
"""


def test_old_database_is_backed_up_and_upgraded(tmp_path):
    db = tmp_path / "cpu_scheduler.db"
    with sqlite3.connect(db) as conn:
        conn.executescript(OLD_SCHEMA)
    conn.close()
    history = SimulationHistory(db)
    backups = list(tmp_path.glob("cpu_scheduler.pre-accounts-*.db"))
    assert len(backups) == 1 and history.pre_accounts_backup() == backups[0].name
    with sqlite3.connect(backups[0]) as conn:  # the backup is the untouched old database
        columns = {r[1] for r in conn.execute("PRAGMA table_info(simulations)")}
    conn.close()
    assert "user_id" not in columns
    assert history.unowned_count() == 1 and history.legacy_import_state() == "pending"
    assert history.load(1).total_time == 5  # old runs still open
    user, _ = AccountStore(db).sign_up("Alice", "a@example.com", PASSWORD, PASSWORD)
    assert history.claim_unowned(user.id) == 1
    assert history.count(owner=user.id) == 1 and history.unowned_count() == 0
    assert history.legacy_import_state() == "imported"


def test_new_database_needs_no_backup(tmp_path):
    SimulationHistory(tmp_path / "fresh.db")
    assert list(tmp_path.glob("*.pre-accounts-*")) == []
