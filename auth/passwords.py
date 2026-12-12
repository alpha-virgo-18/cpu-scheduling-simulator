"""Password, recovery-code and session-token handling (standard library only).

Secrets (passwords and recovery codes) are stored only as salted scrypt hashes in the
self-describing format ``scrypt$<n>$<r>$<p>$<salt hex>$<hash hex>``, so the cost
parameters travel with each hash. Comparison is constant-time. Session tokens are
random; only their SHA-256 digest is stored in the database.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets

SCRYPT_N = 2 ** 14  # CPU/memory cost (about 16 MB and a few tens of milliseconds)
SCRYPT_R = 8
SCRYPT_P = 1
SALT_BYTES = 16
KEY_BYTES = 32

# Recovery codes avoid look-alike characters (no 0/O, no 1/I).
RECOVERY_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
RECOVERY_GROUPS = 4
RECOVERY_GROUP_SIZE = 5

_dummy_hash: str | None = None


def _derive(secret: str, salt: bytes, n: int, r: int, p: int, length: int) -> bytes:
    return hashlib.scrypt(secret.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=length,
                          maxmem=128 * n * r * 2)


def hash_secret(secret: str) -> str:
    """Return a salted scrypt hash of ``secret`` for storage."""
    salt = secrets.token_bytes(SALT_BYTES)
    key = _derive(secret, salt, SCRYPT_N, SCRYPT_R, SCRYPT_P, KEY_BYTES)
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${salt.hex()}${key.hex()}"


def verify_secret(secret: str, stored: str | None) -> bool:
    """Check ``secret`` against a stored hash in constant time.

    With ``stored=None`` (unknown account) a dummy hash is still computed, so the time
    taken does not reveal whether an e-mail address is registered.
    """
    global _dummy_hash
    if stored is None:
        if _dummy_hash is None:
            _dummy_hash = hash_secret(secrets.token_hex(8))
        stored, result = _dummy_hash, False
    else:
        result = True
    try:
        scheme, n, r, p, salt_hex, key_hex = stored.split("$")
        if scheme != "scrypt":
            return False
        expected = bytes.fromhex(key_hex)
        actual = _derive(secret, bytes.fromhex(salt_hex), int(n), int(r), int(p), len(expected))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected) and result


def generate_recovery_code() -> str:
    """A one-time recovery code such as ``K7Q2M-9XWPA-3HZRT-B6N4C`` (about 100 bits)."""
    groups = ("".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(RECOVERY_GROUP_SIZE))
              for _ in range(RECOVERY_GROUPS))
    return "-".join(groups)


def normalize_recovery_code(code: str) -> str:
    """Upper-case without spaces or hyphens, so typing variations still match."""
    return "".join(ch for ch in str(code).upper() if ch.isalnum())


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def token_digest(token: str) -> str:
    """SHA-256 of a session token; the token itself is never stored in the database."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
