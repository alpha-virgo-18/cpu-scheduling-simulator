"""The "Remember me" token file is encrypted with Windows DPAPI (auth/secure_store.py)."""
import base64
import json

import pytest

from auth import secure_store
from auth.secure_store import (SecureStoreError, protect, read_session_token, unprotect,
                               write_session_token)

pytestmark = pytest.mark.skipif(not secure_store.available(), reason="Windows DPAPI only")
TOKEN = "Zx8-very-secret-session-token_123"


def test_protect_round_trip_and_ciphertext_hides_the_data():
    blob = protect(TOKEN.encode())
    assert TOKEN.encode() not in blob
    assert unprotect(blob).decode() == TOKEN


def test_changed_blob_is_rejected():
    blob = bytearray(protect(TOKEN.encode()))
    blob[-5] ^= 0xFF
    with pytest.raises(SecureStoreError):
        unprotect(bytes(blob))


def test_session_file_never_contains_the_plain_token(tmp_path):
    path = tmp_path / "session.json"
    write_session_token(path, TOKEN)
    text = path.read_text(encoding="utf-8")
    assert TOKEN not in text
    data = json.loads(text)
    assert data["version"] == 2 and "token" not in data
    assert read_session_token(path) == TOKEN


def test_tampered_session_file_is_ignored(tmp_path):
    path = tmp_path / "session.json"
    write_session_token(path, TOKEN)
    data = json.loads(path.read_text(encoding="utf-8"))
    blob = bytearray(base64.b64decode(data["token_protected"]))
    blob[-3] ^= 0x01
    data["token_protected"] = base64.b64encode(bytes(blob)).decode()
    path.write_text(json.dumps(data), encoding="utf-8")
    assert read_session_token(path) is None


def test_old_plain_session_file_is_read_once_and_upgraded(tmp_path):
    path = tmp_path / "session.json"
    path.write_text(json.dumps({"token": TOKEN}), encoding="utf-8")
    assert read_session_token(path) == TOKEN
    assert TOKEN not in path.read_text(encoding="utf-8")  # rewritten encrypted
    assert read_session_token(path) == TOKEN


@pytest.mark.parametrize("content", ["", "not json", "[]", '{"token": 5}',
                                     '{"token_protected": "%%% not base64"}'])
def test_damaged_session_files_give_no_token(tmp_path, content):
    path = tmp_path / "session.json"
    path.write_text(content, encoding="utf-8")
    assert read_session_token(path) is None


def test_missing_session_file_gives_no_token(tmp_path):
    assert read_session_token(tmp_path / "missing.json") is None
