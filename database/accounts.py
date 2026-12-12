"""Local user accounts stored in cpu_scheduler.db (tables defined in database/store.py).

Accounts live only on this computer. Passwords and recovery codes are stored as salted
scrypt hashes (auth/passwords.py); "remember me" tokens are stored as SHA-256 digests.
Plain passwords, codes and tokens are never stored or logged. All statements are
parameterised.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable

from auth.passwords import (generate_recovery_code, hash_secret, new_session_token,
                            normalize_recovery_code, token_digest, verify_secret)
from auth.validation import (AccountError, first_name, initials, normalize_email,
                             validate_display_name, validate_email, validate_new_password)
from database.store import connect

class GoogleLinkRequired(AccountError):
    """The Google e-mail belongs to an existing local account; its password is needed once."""

    def __init__(self, email: str):
        super().__init__("An account with this e-mail address already exists on this computer. "
                         "Enter its password once to link it with Google sign-in.", "password")
        self.email = email


MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 5
SESSION_DAYS = 30
SIGN_IN_FAILED = "Incorrect e-mail or password."


@dataclass(frozen=True)
class User:
    id: int
    display_name: str
    email: str
    has_password: bool
    google_linked: bool
    picture_url: str | None
    created_at: str
    last_login_at: str | None  # previous sign-in (None on the very first one)

    @property
    def first_name(self) -> str:
        return first_name(self.display_name)

    @property
    def initials(self) -> str:
        return initials(self.display_name)


def _user(row, previous_login: str | None = None, use_previous: bool = False) -> User:
    return User(id=row["id"], display_name=row["display_name"], email=row["email"],
                has_password=row["password_hash"] is not None,
                google_linked=row["google_sub"] is not None, picture_url=row["picture_url"],
                created_at=row["created_at"],
                last_login_at=previous_login if use_previous else row["last_login_at"])


def _google_display_name(name: str, email: str) -> str:
    """Google's display name made safe for this app (falls back to the e-mail's local part)."""
    cleaned = "".join(ch for ch in " ".join(str(name or "").split())
                      if ch not in "<>" and ord(ch) >= 32)[:40].strip()
    return cleaned or email.split("@")[0][:40]


class AccountStore:
    """All account operations. ``now`` can be replaced in tests to control time."""

    def __init__(self, db_path: str | Path, now: Callable[[], datetime] = datetime.now):
        self.db_path = Path(db_path)
        self._now = now

    def _stamp(self) -> str:
        return self._now().isoformat(timespec="seconds")

    # ------------------------------------------------------------------ sign up / in
    def sign_up(self, display_name: str, email: str, password: str,
                confirm: str) -> tuple[User, str]:
        """Create an account; returns the signed-in user and a one-time recovery code."""
        name = validate_display_name(display_name)
        address = validate_email(email)
        validate_new_password(password, confirm)
        code = generate_recovery_code()
        password_hash = hash_secret(password)
        recovery_hash = hash_secret(normalize_recovery_code(code))
        with connect(self.db_path) as conn:
            if conn.execute("SELECT 1 FROM users WHERE email = ?", (address,)).fetchone():
                raise AccountError("An account with this e-mail already exists. Sign in "
                                   "instead, or use “Forgot password?”.", "email")
            now = self._stamp()
            cur = conn.execute(
                "INSERT INTO users (display_name, email, password_hash, recovery_hash, "
                "created_at, last_login_at) VALUES (?, ?, ?, ?, ?, ?)",
                (name, address, password_hash, recovery_hash, now, now))
            row = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
        return _user(row, previous_login=None, use_previous=True), code

    def sign_in(self, email: str, password: str) -> User:
        """Check the password; after MAX_FAILED_ATTEMPTS the account locks for a while."""
        address = normalize_email(email)
        if not address:
            raise AccountError("Enter your e-mail address.", "email")
        if not password:
            raise AccountError("Enter your password.", "password")
        with connect(self.db_path) as conn:
            row = conn.execute("SELECT * FROM users WHERE email = ?", (address,)).fetchone()
            if row is None:
                verify_secret(password, None)  # same work as a real check (no e-mail probing)
                raise AccountError(SIGN_IN_FAILED, "password")
            self._check_lock(row)
            if row["password_hash"] is None:
                raise AccountError("This account signs in with Google. Use “Continue with "
                                   "Google”.", "email")
            if not verify_secret(password, row["password_hash"]):
                self._record_failure(conn, row)
            previous = row["last_login_at"]
            conn.execute("UPDATE users SET failed_attempts = 0, locked_until = NULL, "
                         "last_login_at = ? WHERE id = ?", (self._stamp(), row["id"]))
        return _user(row, previous_login=previous, use_previous=True)

    def _check_lock(self, row) -> None:
        if row["locked_until"]:
            until = datetime.fromisoformat(row["locked_until"])
            if until > self._now():
                minutes = max(1, -(-int((until - self._now()).total_seconds()) // 60))
                raise AccountError(f"Too many failed attempts. Try again in {minutes} "
                                   f"minute{'s' if minutes != 1 else ''}.", None)

    def _record_failure(self, conn, row, message: str = SIGN_IN_FAILED,
                        field: str = "password") -> None:
        attempts = row["failed_attempts"] + 1
        if attempts >= MAX_FAILED_ATTEMPTS:
            until = (self._now() + timedelta(minutes=LOCKOUT_MINUTES)).isoformat(timespec="seconds")
            conn.execute("UPDATE users SET failed_attempts = 0, locked_until = ? WHERE id = ?",
                         (until, row["id"]))
            conn.commit()
            raise AccountError(f"Too many failed attempts. Try again in {LOCKOUT_MINUTES} "
                               "minutes.", None)
        conn.execute("UPDATE users SET failed_attempts = ? WHERE id = ?", (attempts, row["id"]))
        conn.commit()  # keep the count even though the error below rolls back the rest
        raise AccountError(message, field)

    # ------------------------------------------------------------------ Google
    def sign_in_with_google(self, sub: str, email: str, name: str, picture: str | None,
                            email_verified: bool) -> User:
        """Sign in (or create an account) from a verified Google identity.

        A local account with the same e-mail is never taken over silently: GoogleLinkRequired
        asks for that account's password first (see link_google).
        """
        if not sub:
            raise AccountError("Google did not return an account ID.")
        address = validate_email(email)
        if not email_verified:
            raise AccountError("Your Google e-mail address is not verified. Verify it with "
                               "Google and try again.")
        with connect(self.db_path) as conn:
            row = conn.execute("SELECT * FROM users WHERE google_sub = ?", (sub,)).fetchone()
            if row is not None:
                previous = row["last_login_at"]
                conn.execute("UPDATE users SET last_login_at = ?, picture_url = ? WHERE id = ?",
                             (self._stamp(), picture, row["id"]))
                return _user(row, previous_login=previous, use_previous=True)
            row = conn.execute("SELECT * FROM users WHERE email = ?", (address,)).fetchone()
            if row is not None:
                if row["google_sub"] is not None:
                    raise AccountError("This e-mail address is already linked to a different "
                                       "Google account.", "email")
                raise GoogleLinkRequired(address)
            now = self._stamp()
            cur = conn.execute(
                "INSERT INTO users (display_name, email, google_sub, picture_url, created_at, "
                "last_login_at) VALUES (?, ?, ?, ?, ?, ?)",
                (_google_display_name(name, address), address, sub, picture, now, now))
            row = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
        return _user(row, previous_login=None, use_previous=True)

    def link_google(self, email: str, password: str, sub: str, picture: str | None) -> User:
        """Attach a Google identity to an existing local account after checking its password."""
        address = validate_email(email)
        if not password:
            raise AccountError("Enter the password of your existing account.", "password")
        with connect(self.db_path) as conn:
            row = conn.execute("SELECT * FROM users WHERE email = ?", (address,)).fetchone()
            if row is None or row["password_hash"] is None:
                raise AccountError("There is no password account with this e-mail address.")
            self._check_lock(row)
            if not verify_secret(password, row["password_hash"]):
                self._record_failure(conn, row, "That password is not correct.", "password")
            if conn.execute("SELECT 1 FROM users WHERE google_sub = ? AND id != ?",
                            (sub, row["id"])).fetchone():
                raise AccountError("This Google account is already linked to another account.")
            previous = row["last_login_at"]
            conn.execute("UPDATE users SET google_sub = ?, picture_url = ?, failed_attempts = 0, "
                         "locked_until = NULL, last_login_at = ? WHERE id = ?",
                         (sub, picture, self._stamp(), row["id"]))
            row = conn.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone()
        return _user(row, previous_login=previous, use_previous=True)

    def get_user(self, user_id: int) -> User | None:
        with connect(self.db_path) as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return _user(row) if row else None

    # ------------------------------------------------------------------ passwords
    def change_password(self, user_id: int, current: str, new: str, confirm: str) -> None:
        with connect(self.db_path) as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if row is None:
                raise AccountError("This account no longer exists.")
            if row["password_hash"] is not None:
                self._check_lock(row)
                if not verify_secret(current, row["password_hash"]):
                    self._record_failure(conn, row, "Your current password is not correct.",
                                         "current")
            validate_new_password(new, confirm)
            conn.execute("UPDATE users SET password_hash = ?, failed_attempts = 0 WHERE id = ?",
                         (hash_secret(new), user_id))

    def reset_password(self, email: str, recovery_code: str, new: str, confirm: str) -> str:
        """Set a new password with the recovery code; returns a NEW one-time code.

        All remembered sign-ins of the account are ended.
        """
        address = validate_email(email)
        code = normalize_recovery_code(recovery_code)
        if not code:
            raise AccountError("Enter your recovery code.", "code")
        with connect(self.db_path) as conn:
            row = conn.execute("SELECT * FROM users WHERE email = ?", (address,)).fetchone()
            if row is None or row["recovery_hash"] is None:
                verify_secret(code, None)
                raise AccountError("The e-mail address or recovery code is not correct.", "code")
            self._check_lock(row)
            if not verify_secret(code, row["recovery_hash"]):
                self._record_failure(conn, row, "The e-mail address or recovery code is not "
                                     "correct.", "code")
            validate_new_password(new, confirm)
            new_code = generate_recovery_code()
            conn.execute("UPDATE users SET password_hash = ?, recovery_hash = ?, "
                         "failed_attempts = 0, locked_until = NULL WHERE id = ?",
                         (hash_secret(new), hash_secret(normalize_recovery_code(new_code)),
                          row["id"]))
            conn.execute("DELETE FROM sessions WHERE user_id = ?", (row["id"],))
        return new_code

    # ------------------------------------------------------------------ remember me
    def create_session(self, user_id: int, days: int = SESSION_DAYS) -> str:
        """Return a random token for the session file; only its digest is stored."""
        token = new_session_token()
        now = self._now()
        with connect(self.db_path) as conn:
            conn.execute("DELETE FROM sessions WHERE expires_at < ?",
                         (now.isoformat(timespec="seconds"),))
            conn.execute("INSERT INTO sessions (token_digest, user_id, created_at, expires_at) "
                         "VALUES (?, ?, ?, ?)",
                         (token_digest(token), user_id, now.isoformat(timespec="seconds"),
                          (now + timedelta(days=days)).isoformat(timespec="seconds")))
        return token

    def user_for_session(self, token: str) -> User | None:
        """The user of a valid, unexpired token (and record the sign-in), else None."""
        if not token:
            return None
        with connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT u.*, s.expires_at AS session_expires FROM sessions s "
                "JOIN users u ON u.id = s.user_id WHERE s.token_digest = ?",
                (token_digest(token),)).fetchone()
            if row is None:
                return None
            if datetime.fromisoformat(row["session_expires"]) < self._now():
                conn.execute("DELETE FROM sessions WHERE token_digest = ?", (token_digest(token),))
                return None
            previous = row["last_login_at"]
            conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?",
                         (self._stamp(), row["id"]))
        return _user(row, previous_login=previous, use_previous=True)

    def end_session(self, token: str) -> None:
        if token:
            with connect(self.db_path) as conn:
                conn.execute("DELETE FROM sessions WHERE token_digest = ?", (token_digest(token),))

    # ------------------------------------------------------------------ per-user settings
    def load_settings(self, user_id: int) -> dict:
        with connect(self.db_path) as conn:
            row = conn.execute("SELECT settings_json FROM users WHERE id = ?",
                               (user_id,)).fetchone()
        try:
            data = json.loads(row["settings_json"]) if row else {}
        except (TypeError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def save_settings(self, user_id: int, settings: dict) -> None:
        with connect(self.db_path) as conn:
            conn.execute("UPDATE users SET settings_json = ? WHERE id = ?",
                         (json.dumps(settings), user_id))

    def user_count(self) -> int:
        with connect(self.db_path) as conn:
            return int(conn.execute("SELECT COUNT(*) FROM users").fetchone()[0])
