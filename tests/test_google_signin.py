"""Google sign-in with mocked Google: client file, the loopback flow (a real local HTTP
round-trip), token checks, account creation / linking and the sign-in screen."""
import json
import threading
import urllib.parse
import urllib.request

import pytest

from auth import google_oauth
from auth.google_oauth import (GoogleClientConfig, GoogleProfile, GoogleSignInError,
                               GoogleSignInFlow, load_client_config, pkce_pair)
from auth.validation import AccountError
from database.accounts import AccountStore, GoogleLinkRequired

CLIENT = GoogleClientConfig("123-abc.apps.googleusercontent.com", "secret-xyz")
PASSWORD = "password123"


def client_file(path, kind="installed", **overrides):
    entry = {"client_id": CLIENT.client_id, "client_secret": CLIENT.client_secret,
             "auth_uri": "https://accounts.google.com/o/oauth2/auth",
             "token_uri": "https://oauth2.googleapis.com/token",
             "redirect_uris": ["http://localhost"], **overrides}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({kind: entry}), encoding="utf-8")
    return path


# ---------------------------------------------------------------- client file
def test_load_desktop_client_file(tmp_path):
    config = load_client_config(client_file(tmp_path / "c.json"))
    assert config.client_id == CLIENT.client_id and config.client_secret == "secret-xyz"


@pytest.mark.parametrize("setup, message", [
    (lambda p: None, "not set up"),
    (lambda p: p.write_text("{not json", encoding="utf-8"), "could not be read"),
    (lambda p: client_file(p, kind="web"), "Web application"),
    (lambda p: client_file(p, client_id="nope"), "no valid client ID"),
])
def test_bad_client_files(tmp_path, setup, message):
    path = tmp_path / "google_oauth_client.json"
    setup(path)
    with pytest.raises(GoogleSignInError, match=message) as info:
        load_client_config(path)
    assert info.value.kind == "config"


def test_pkce_pair():
    verifier, challenge = pkce_pair()
    assert 43 <= len(verifier) <= 128 and "=" not in challenge
    assert pkce_pair()[0] != verifier


# ---------------------------------------------------------------- the flow
class FakeGoogle:
    """Plays the browser + Google: answers the loopback redirect, issues fake tokens."""

    def __init__(self, reply=None, claims=None, open_ok=True):
        self.reply = reply  # function(query) -> redirect parameters, or None (never answers)
        self.claims = claims or {}
        self.open_ok = open_ok
        self.query: dict = {}
        self.exchanged: dict = {}

    def open_browser(self, url: str) -> bool:
        self.query = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))
        if self.reply is not None:
            target = self.query["redirect_uri"] + "?" + urllib.parse.urlencode(
                self.reply(self.query))
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            threading.Thread(target=lambda: opener.open(target, timeout=5).read(),
                             daemon=True).start()
        return self.open_ok

    def exchange(self, config, code, verifier, redirect_uri):
        self.exchanged = {"code": code, "verifier": verifier, "redirect_uri": redirect_uri}
        return {"id_token": "header.payload.signature", "access_token": "discarded"}

    def verify(self, token, client_id):
        claims = {"sub": "google-sub-1", "email": "ayesha@gmail.com", "email_verified": True,
                  "name": "Ayesha Khan", "picture": "https://example.com/a.png",
                  "nonce": self.query.get("nonce"), "iss": "https://accounts.google.com",
                  "aud": client_id}
        claims.update(self.claims)
        return claims

    def flow(self, timeout=5):
        return GoogleSignInFlow(CLIENT, open_browser=self.open_browser, exchange=self.exchange,
                                verify=self.verify, timeout=timeout)


def ok_reply(query):
    return {"code": "auth-code-1", "state": query["state"], "scope": "openid email profile"}


def test_successful_flow_round_trip():
    google = FakeGoogle(reply=ok_reply)
    flow = google.flow()
    url = flow.start()
    assert url.startswith("https://accounts.google.com/o/oauth2/v2/auth?")
    q = google.query
    assert q["response_type"] == "code" and q["scope"] == "openid email profile"
    assert q["code_challenge_method"] == "S256" and q["client_id"] == CLIENT.client_id
    assert q["redirect_uri"].startswith("http://127.0.0.1:") and q["state"] and q["nonce"]
    profile = flow.wait()
    assert profile == GoogleProfile("google-sub-1", "ayesha@gmail.com", True, "Ayesha Khan",
                                    "https://example.com/a.png")
    assert google.exchanged["code"] == "auth-code-1"
    assert google.exchanged["redirect_uri"] == q["redirect_uri"]
    # the PKCE verifier proves we started the request: its S256 hash is the challenge
    import base64
    import hashlib
    digest = hashlib.sha256(google.exchanged["verifier"].encode()).digest()
    assert base64.urlsafe_b64encode(digest).rstrip(b"=").decode() == q["code_challenge"]


def test_forged_state_is_rejected():
    google = FakeGoogle(reply=lambda q: {"code": "c", "state": "forged"})
    flow = google.flow()
    flow.start()
    with pytest.raises(GoogleSignInError, match="did not match") as info:
        flow.wait()
    assert info.value.kind == "invalid" and google.exchanged == {}  # code never exchanged


def test_user_declines_consent():
    google = FakeGoogle(reply=lambda q: {"error": "access_denied", "state": q["state"]})
    flow = google.flow()
    flow.start()
    with pytest.raises(GoogleSignInError) as info:
        flow.wait()
    assert info.value.kind == "denied"


def test_cancel_and_timeout():
    flow = FakeGoogle(reply=None).flow(timeout=5)
    flow.start()
    threading.Timer(0.2, flow.cancel).start()
    with pytest.raises(GoogleSignInError) as info:
        flow.wait()
    assert info.value.kind == "cancelled"
    flow = FakeGoogle(reply=None).flow(timeout=0.3)
    flow.start()
    with pytest.raises(GoogleSignInError) as info:
        flow.wait()
    assert info.value.kind == "timeout"


def test_browser_that_cannot_open():
    with pytest.raises(GoogleSignInError, match="web browser"):
        FakeGoogle(open_ok=False).flow().start()


def test_token_for_another_request_is_rejected():
    google = FakeGoogle(reply=ok_reply, claims={"nonce": "someone-elses"})
    flow = google.flow()
    flow.start()
    with pytest.raises(GoogleSignInError, match="does not belong"):
        flow.wait()


def test_verify_wrapper_maps_google_auth_errors(monkeypatch):
    from google.auth import exceptions
    from google.oauth2 import id_token

    def expired(*_a, **_k):
        raise ValueError("Token expired, 1700000000 < 1700000500")
    monkeypatch.setattr(id_token, "verify_oauth2_token", expired)
    with pytest.raises(GoogleSignInError, match="could not be verified") as info:
        google_oauth.verify_id_token("t", CLIENT.client_id)
    assert info.value.kind == "invalid"

    def offline(*_a, **_k):
        raise exceptions.TransportError("no route")
    monkeypatch.setattr(id_token, "verify_oauth2_token", offline)
    with pytest.raises(GoogleSignInError) as info:
        google_oauth.verify_id_token("t", CLIENT.client_id)
    assert info.value.kind == "network"

    monkeypatch.setattr(id_token, "verify_oauth2_token",
                        lambda *a, **k: {"iss": "https://evil.example", "sub": "1"})
    with pytest.raises(GoogleSignInError, match="not issued by Google"):
        google_oauth.verify_id_token("t", CLIENT.client_id)


def test_exchange_maps_http_and_network_errors(monkeypatch):
    import requests

    class Reply:
        status_code = 400

        def json(self):
            return {"error": "invalid_grant", "error_description": "Bad Request"}
    monkeypatch.setattr(requests, "post", lambda *a, **k: Reply())
    with pytest.raises(GoogleSignInError, match="Bad Request"):
        google_oauth.exchange_code(CLIENT, "c", "v", "http://127.0.0.1:1/")

    def offline(*_a, **_k):
        raise requests.ConnectionError("offline")
    monkeypatch.setattr(requests, "post", offline)
    with pytest.raises(GoogleSignInError) as info:
        google_oauth.exchange_code(CLIENT, "c", "v", "http://127.0.0.1:1/")
    assert info.value.kind == "network"


# ---------------------------------------------------------------- accounts
@pytest.fixture
def store(tmp_path):
    return AccountStore(tmp_path / "acc.db")


def test_new_google_user_gets_an_account(store):
    user = store.sign_in_with_google("sub-1", "Ayesha@Gmail.com", "Ayesha <Khan>",
                                     "https://x/p.png", True)
    assert user.email == "ayesha@gmail.com" and user.display_name == "Ayesha Khan"
    assert user.google_linked and not user.has_password and user.last_login_at is None
    again = store.sign_in_with_google("sub-1", "ayesha@gmail.com", "Ayesha", None, True)
    assert again.id == user.id and again.last_login_at is not None
    with pytest.raises(AccountError, match="signs in with Google"):
        store.sign_in("ayesha@gmail.com", "anything at all")


def test_unverified_google_email_is_refused(store):
    with pytest.raises(AccountError, match="not verified"):
        store.sign_in_with_google("sub-1", "a@gmail.com", "A", None, False)


def test_existing_email_requires_linking_with_the_password(store):
    local, _code = store.sign_up("Ali Raza", "ali@gmail.com", PASSWORD, PASSWORD)
    with pytest.raises(GoogleLinkRequired) as info:
        store.sign_in_with_google("sub-9", "ali@gmail.com", "Ali", None, True)
    assert info.value.email == "ali@gmail.com"
    with pytest.raises(AccountError, match="not correct"):
        store.link_google("ali@gmail.com", "wrong password", "sub-9", None)
    linked = store.link_google("ali@gmail.com", PASSWORD, "sub-9", "https://x/p.png")
    assert linked.id == local.id and linked.google_linked and linked.has_password
    assert store.sign_in_with_google("sub-9", "ali@gmail.com", "Ali", None, True).id == local.id
    assert store.sign_in("ali@gmail.com", PASSWORD).id == local.id  # password still works


def test_google_only_account_can_set_a_password(store):
    user = store.sign_in_with_google("sub-1", "z@gmail.com", "Zara", None, True)
    store.change_password(user.id, "", "new password 1", "new password 1")
    assert store.sign_in("z@gmail.com", "new password 1").id == user.id


# ---------------------------------------------------------------- sign-in screen
@pytest.fixture
def screen(qapp, tmp_path, dialogs):
    from main import create_app_window
    windows = []

    def make(configured=True):
        if configured:
            client_file(tmp_path / "config" / "google_oauth_client.json")
        state, window = create_app_window(tmp_path / "cpu_scheduler.db",
                                          tmp_path / "settings.json")
        windows.append(window)
        return state, window
    yield make
    for window in windows:
        window.close()


def run_google(window, qapp, google):
    import time
    auth = window.auth
    auth.flow_factory = lambda config: google.flow()
    auth._start_google("sign_in")
    deadline = time.time() + 10
    while auth._google_worker is not None and time.time() < deadline:
        qapp.processEvents()
        time.sleep(0.02)
    qapp.processEvents()


def test_button_disabled_without_client_file(screen):
    state, window = screen(configured=False)
    assert not state.google_configured
    assert not window.auth.google_btn.isEnabled()
    assert window.auth.google_note.isVisibleTo(window.auth)


def test_google_sign_in_from_the_screen(screen, qapp):
    state, window = screen()
    assert window.auth.google_btn.isEnabled()
    run_google(window, qapp, FakeGoogle(reply=ok_reply))
    assert state.user is not None and state.user.email == "ayesha@gmail.com"
    assert window.root_stack.currentWidget() is window.shell
    assert window.pages["dashboard"].header.title_label.text() == "Welcome, Ayesha"


def test_google_failure_returns_to_the_form(screen, qapp):
    state, window = screen()
    run_google(window, qapp, FakeGoogle(reply=lambda q: {"error": "access_denied",
                                                          "state": q["state"]}))
    auth = window.auth
    assert state.user is None and auth.sign_in_panel.isVisibleTo(auth)
    assert "cancelled the Google sign-in" in auth.sign_in_panel.message.text()


def test_google_link_flow_on_the_screen(screen, qapp):
    state, window = screen()
    state.sign_up("Ayesha K", "ayesha@gmail.com", PASSWORD, PASSWORD)
    state.sign_out()
    run_google(window, qapp, FakeGoogle(reply=ok_reply))
    auth = window.auth
    assert state.user is None and auth.link_panel.isVisibleTo(auth)
    assert "ayesha@gmail.com" in auth.link_panel.subtitle.text()
    auth.link_panel.fields["password"].setText("wrong password")
    auth._link_google()
    assert state.user is None and "not correct" in auth.link_panel.message.text()
    auth.link_panel.fields["password"].setText(PASSWORD)
    auth._link_google()
    assert state.user is not None and state.user.google_linked
