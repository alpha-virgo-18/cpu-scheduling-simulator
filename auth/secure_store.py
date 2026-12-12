"""Protection of the "Remember me" token file with Windows DPAPI.

The token is encrypted with ``CryptProtectData`` for the current Windows user, so the file
``session.json`` is useless when copied to another user account or another computer. An
app-specific entropy value additionally binds it to this program. Pure Python (ctypes); no
Qt, no SQL.

File format (version 2)::

    {"version": 2, "token_protected": "<base64 DPAPI blob>"}

Older files (``{"token": "<plain token>"}``) are still read once and immediately rewritten
in the protected format.
"""
from __future__ import annotations

import base64
import json
import logging
import sys
from pathlib import Path

log = logging.getLogger("cpu_scheduler")

_ENTROPY = b"CPUSchedulingSimulator/remember-me/v2"
_DESCRIPTION = "CPU Scheduling Simulator sign-in"
_CRYPTPROTECT_UI_FORBIDDEN = 0x01
FORMAT_VERSION = 2


class SecureStoreError(Exception):
    """Encryption or decryption with DPAPI failed (or is not available)."""


def available() -> bool:
    return sys.platform == "win32"


def _api():
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    blob_p = ctypes.POINTER(Blob)
    crypt32.CryptProtectData.argtypes = [blob_p, wintypes.LPCWSTR, blob_p, ctypes.c_void_p,
                                         ctypes.c_void_p, wintypes.DWORD, blob_p]
    crypt32.CryptProtectData.restype = wintypes.BOOL
    crypt32.CryptUnprotectData.argtypes = [blob_p, ctypes.c_void_p, blob_p, ctypes.c_void_p,
                                           ctypes.c_void_p, wintypes.DWORD, blob_p]
    crypt32.CryptUnprotectData.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    return ctypes, Blob, crypt32, kernel32


def _call(function_name: str, data: bytes) -> bytes:
    if not available():
        raise SecureStoreError("Windows data protection (DPAPI) is not available")
    ctypes, Blob, crypt32, kernel32 = _api()
    buffers = [ctypes.create_string_buffer(data, len(data)),
               ctypes.create_string_buffer(_ENTROPY, len(_ENTROPY))]
    source = Blob(len(data), ctypes.cast(buffers[0], ctypes.POINTER(ctypes.c_char)))
    entropy = Blob(len(_ENTROPY), ctypes.cast(buffers[1], ctypes.POINTER(ctypes.c_char)))
    result = Blob()
    function = getattr(crypt32, function_name)
    description = _DESCRIPTION if function_name == "CryptProtectData" else None
    ok = function(ctypes.byref(source), description, ctypes.byref(entropy), None, None,
                  _CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(result))
    if not ok:
        raise SecureStoreError(f"{function_name} failed (Windows error {ctypes.get_last_error()})")
    try:
        return ctypes.string_at(result.pbData, result.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(result.pbData, ctypes.c_void_p))


def protect(data: bytes) -> bytes:
    """Encrypt ``data`` for the current Windows user."""
    return _call("CryptProtectData", data)


def unprotect(blob: bytes) -> bytes:
    """Decrypt a blob made by :func:`protect`; raises SecureStoreError if it was changed,
    belongs to another Windows user or computer, or was made by another program."""
    return _call("CryptUnprotectData", blob)


# --------------------------------------------------------------------------- session file

def write_session_token(path: str | Path, token: str) -> None:
    """Save the "Remember me" token encrypted. Raises OSError or SecureStoreError."""
    blob = protect(token.encode("utf-8"))
    content = {"version": FORMAT_VERSION,
               "token_protected": base64.b64encode(blob).decode("ascii")}
    Path(path).write_text(json.dumps(content), encoding="utf-8")


def read_session_token(path: str | Path) -> str | None:
    """The saved token, or None when there is none or it cannot be used (damaged file,
    another Windows user or computer). A file in the old plain format is upgraded."""
    path = Path(path)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    protected = data.get("token_protected")
    if isinstance(protected, str):
        try:
            return unprotect(base64.b64decode(protected, validate=True)).decode("utf-8")
        except (SecureStoreError, ValueError) as exc:
            log.warning("Saved sign-in could not be decrypted: %s", exc)
            return None
    token = data.get("token")  # format 1: plain token
    if not isinstance(token, str):
        return None
    try:
        write_session_token(path, token)
    except (OSError, SecureStoreError) as exc:
        log.warning("Could not upgrade the saved sign-in file: %s", exc)
    return token
