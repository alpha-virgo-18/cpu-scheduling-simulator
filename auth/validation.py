"""Input rules for accounts, with readable messages tied to the form field at fault."""
from __future__ import annotations

import re

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128
MAX_NAME_LENGTH = 40
MAX_EMAIL_LENGTH = 254

_EMAIL = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+"
    r"@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$")


class AccountError(ValueError):
    """A sign-in / sign-up problem to show to the user.

    ``field`` names the form field to highlight: "name", "email", "password", "confirm",
    "current" or "code" (None when it concerns the whole form).
    """

    def __init__(self, message: str, field: str | None = None):
        super().__init__(message)
        self.message = message
        self.field = field


def normalize_email(email: object) -> str:
    return str(email or "").strip().lower()


def validate_email(email: object) -> str:
    """Return the normalised address or raise AccountError."""
    address = normalize_email(email)
    if not address:
        raise AccountError("Enter your e-mail address.", "email")
    if len(address) > MAX_EMAIL_LENGTH or not _EMAIL.match(address):
        raise AccountError("Enter a valid e-mail address, e.g. name@example.com.", "email")
    return address


def validate_display_name(name: object) -> str:
    text = " ".join(str(name or "").split())  # trim and collapse inner whitespace
    if not text:
        raise AccountError("Enter your name.", "name")
    if len(text) > MAX_NAME_LENGTH:
        raise AccountError(f"Name must be at most {MAX_NAME_LENGTH} characters.", "name")
    if any(ch in text for ch in "<>") or any(ord(ch) < 32 for ch in text):
        raise AccountError("Name cannot contain < > or control characters.", "name")
    return text


def validate_new_password(password: str, confirm: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise AccountError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.",
                           "password")
    if len(password) > MAX_PASSWORD_LENGTH:
        raise AccountError(f"Password must be at most {MAX_PASSWORD_LENGTH} characters.",
                           "password")
    if not password.strip():
        raise AccountError("Password cannot be only spaces.", "password")
    if password != confirm:
        raise AccountError("The two passwords do not match.", "confirm")


def first_name(display_name: str) -> str:
    parts = display_name.split()
    return parts[0] if parts else display_name


def initials(display_name: str) -> str:
    parts = [p for p in display_name.split() if p]
    if not parts:
        return "?"
    letters = parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")
    return letters.upper()
