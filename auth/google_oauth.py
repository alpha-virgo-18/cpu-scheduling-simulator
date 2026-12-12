"""Google sign-in for a desktop app: OAuth 2.0 for installed apps (no Qt).

Steps (RFC 8252 and Google's "OAuth 2.0 for desktop apps"):
1. A loopback HTTP server listens on 127.0.0.1 with a random free port.
2. The system browser opens Google's consent page (``response_type=code``, scopes
   ``openid email profile``, a random ``state`` and ``nonce``, PKCE S256 challenge).
   An embedded web view is never used: Google blocks sign-in inside them.
3. Google redirects the browser to ``http://127.0.0.1:<port>/?code=...&state=...``;
   the state must match (protection against forged redirects).
4. The code is exchanged for tokens at Google's token endpoint, proving the PKCE verifier.
5. The ID token is verified with google-auth (Google's signature, audience = our client ID,
   issuer, expiry) and the nonce is compared. Only the profile claims are kept; the
   access token is discarded.

The browser opener, code exchange and token verifier can be replaced (tests use fakes).
"""
from __future__ import annotations

import base64
import hashlib
import http.server
import json
import secrets
import threading
import urllib.parse
import webbrowser
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

SCOPES = "openid email profile"
DEFAULT_AUTH_URI = "https://accounts.google.com/o/oauth2/v2/auth"
DEFAULT_TOKEN_URI = "https://oauth2.googleapis.com/token"
GOOGLE_ISSUERS = ("accounts.google.com", "https://accounts.google.com")
TIMEOUT_SECONDS = 180
SETUP_GUIDE = "docs/GOOGLE_SIGN_IN_SETUP.md"


class GoogleSignInError(Exception):
    """A readable reason why Google sign-in did not complete.

    ``kind``: "config", "cancelled", "denied", "timeout", "network" or "invalid".
    """

    def __init__(self, message: str, kind: str = "invalid"):
        super().__init__(message)
        self.message = message
        self.kind = kind


@dataclass(frozen=True)
class GoogleClientConfig:
    client_id: str
    client_secret: str
    auth_uri: str = DEFAULT_AUTH_URI
    token_uri: str = DEFAULT_TOKEN_URI


@dataclass(frozen=True)
class GoogleProfile:
    sub: str  # Google's permanent account ID
    email: str
    email_verified: bool
    name: str
    picture: str | None


def load_client_config(path: str | Path) -> GoogleClientConfig:
    """Read the "Desktop app" client file downloaded from Google Cloud Console."""
    path = Path(path)
    if not path.exists():
        raise GoogleSignInError(
            f"Google sign-in is not set up on this computer. Save your OAuth client file as "
            f"config/{path.name} (see {SETUP_GUIDE}).", "config")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise GoogleSignInError(f"The Google client file could not be read: {exc}", "config")
    if isinstance(data, dict) and "web" in data:
        raise GoogleSignInError("The Google client file is for a “Web application”. Create a "
                                f"“Desktop app” OAuth client instead (see {SETUP_GUIDE}).",
                                "config")
    installed = data.get("installed") if isinstance(data, dict) else None
    if not isinstance(installed, dict):
        raise GoogleSignInError("The Google client file is not a “Desktop app” OAuth client "
                                f"file (see {SETUP_GUIDE}).", "config")
    client_id = str(installed.get("client_id", ""))
    client_secret = str(installed.get("client_secret", ""))
    if not client_id.endswith(".apps.googleusercontent.com") or not client_secret:
        raise GoogleSignInError("The Google client file has no valid client ID / secret.",
                                "config")
    return GoogleClientConfig(client_id, client_secret,
                              str(installed.get("auth_uri") or DEFAULT_AUTH_URI),
                              str(installed.get("token_uri") or DEFAULT_TOKEN_URI))


def pkce_pair() -> tuple[str, str]:
    """(code_verifier, S256 code_challenge) as defined in RFC 7636."""
    verifier = secrets.token_urlsafe(64)  # 86 characters from the unreserved set
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def exchange_code(config: GoogleClientConfig, code: str, verifier: str,
                  redirect_uri: str) -> dict:
    """Swap the authorisation code for tokens at Google's token endpoint."""
    import requests

    try:
        response = requests.post(config.token_uri, timeout=20, data={
            "code": code, "client_id": config.client_id, "client_secret": config.client_secret,
            "redirect_uri": redirect_uri, "grant_type": "authorization_code",
            "code_verifier": verifier})
    except requests.RequestException:
        raise GoogleSignInError("Could not reach Google. Check your internet connection and "
                                "try again.", "network") from None
    if response.status_code != 200:
        try:
            detail = response.json().get("error_description") or response.json().get("error")
        except ValueError:
            detail = f"HTTP {response.status_code}"
        raise GoogleSignInError(f"Google rejected the sign-in ({detail}).", "invalid")
    return response.json()


def verify_id_token(token: str, client_id: str) -> dict:
    """Check Google's signature, the audience, issuer and expiry; return the claims."""
    from google.auth import exceptions as google_exceptions
    from google.auth.transport.requests import Request
    from google.oauth2 import id_token

    try:
        claims = id_token.verify_oauth2_token(token, Request(), audience=client_id,
                                              clock_skew_in_seconds=10)
    except google_exceptions.TransportError:
        raise GoogleSignInError("Could not reach Google to verify the sign-in. Check your "
                                "internet connection.", "network") from None
    except (ValueError, google_exceptions.GoogleAuthError) as exc:
        raise GoogleSignInError(f"Google's answer could not be verified ({exc}).",
                                "invalid") from None
    if claims.get("iss") not in GOOGLE_ISSUERS:
        raise GoogleSignInError("The sign-in token was not issued by Google.", "invalid")
    return claims


_PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>{title}</title></head>
<body style="font-family:Segoe UI,Arial,sans-serif;text-align:center;padding-top:80px;
background:#f4f6f9;color:#191919"><h2>{title}</h2><p>{text}</p></body></html>"""


class _CallbackServer(http.server.HTTPServer):
    """Loopback server that records the first redirect carrying ``state``."""

    def __init__(self):
        super().__init__(("127.0.0.1", 0), _CallbackHandler)
        self.params: dict[str, str] | None = None
        self.received = threading.Event()


class _CallbackHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802 (http.server naming)
        query = urllib.parse.urlparse(self.path).query
        params = {k: v[0] for k, v in urllib.parse.parse_qs(query).items()}
        if "state" not in params or self.server.received.is_set():
            self.send_response(404)  # favicon and other stray requests
            self.end_headers()
            return
        ok = "code" in params and "error" not in params
        page = _PAGE.format(
            title="Signed in" if ok else "Sign-in not completed",
            text=("You can close this tab and return to the CPU Scheduling Simulator." if ok
                  else "You can close this tab. Return to the simulator to try again."))
        body = page.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        self.server.params = params
        self.server.received.set()

    def log_message(self, *_args):  # keep codes and states out of the console
        pass


class GoogleSignInFlow:
    """One sign-in attempt: ``start()`` opens the browser, ``wait()`` returns the profile."""

    def __init__(self, config: GoogleClientConfig, *,
                 open_browser: Callable[[str], bool] = webbrowser.open,
                 exchange: Callable[..., dict] = exchange_code,
                 verify: Callable[[str, str], dict] = verify_id_token,
                 timeout: float = TIMEOUT_SECONDS):
        self.config = config
        self._open_browser = open_browser
        self._exchange = exchange
        self._verify = verify
        self._timeout = timeout
        self._state = secrets.token_urlsafe(24)
        self._nonce = secrets.token_urlsafe(24)
        self._verifier, self._challenge = pkce_pair()
        self._server: _CallbackServer | None = None
        self._cancelled = False
        self.redirect_uri = ""

    def start(self) -> str:
        """Start the loopback listener, open the browser and return the consent URL."""
        self._server = _CallbackServer()
        port = self._server.server_address[1]
        self.redirect_uri = f"http://127.0.0.1:{port}/"
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.2},
                         daemon=True).start()
        url = self.config.auth_uri + "?" + urllib.parse.urlencode({
            "client_id": self.config.client_id, "redirect_uri": self.redirect_uri,
            "response_type": "code", "scope": SCOPES, "state": self._state,
            "nonce": self._nonce, "code_challenge": self._challenge,
            "code_challenge_method": "S256", "prompt": "select_account"})
        if not self._open_browser(url):
            self._stop()
            raise GoogleSignInError("Could not open your web browser for Google sign-in.",
                                    "config")
        return url

    def cancel(self) -> None:
        self._cancelled = True
        if self._server is not None:
            self._server.received.set()

    def wait(self) -> GoogleProfile:
        """Block until Google redirects back (run this off the GUI thread)."""
        if self._server is None:
            raise RuntimeError("call start() first")
        try:
            arrived = self._server.received.wait(self._timeout)
            params = self._server.params
        finally:
            self._stop()
        if self._cancelled:
            raise GoogleSignInError("Google sign-in was cancelled.", "cancelled")
        if not arrived or params is None:
            raise GoogleSignInError("Google sign-in timed out. Finish signing in within "
                                    f"{int(self._timeout // 60) or 1} minutes and try again.",
                                    "timeout")
        if not secrets.compare_digest(params.get("state", ""), self._state):
            raise GoogleSignInError("The sign-in response did not match this request and was "
                                    "rejected.", "invalid")
        if "error" in params:
            if params["error"] == "access_denied":
                raise GoogleSignInError("You cancelled the Google sign-in (or this Google "
                                        "account is not allowed to use the app yet).", "denied")
            raise GoogleSignInError(f"Google reported an error: {params['error']}.", "invalid")
        tokens = self._exchange(self.config, params.get("code", ""), self._verifier,
                                self.redirect_uri)
        token = tokens.get("id_token")
        if not token:
            raise GoogleSignInError("Google did not return an identity token.", "invalid")
        claims = self._verify(token, self.config.client_id)
        if claims.get("nonce") != self._nonce:
            raise GoogleSignInError("The sign-in token does not belong to this request.",
                                    "invalid")
        return _profile(claims)

    def _stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None


def _profile(claims: dict) -> GoogleProfile:
    email = str(claims.get("email") or "")
    if not claims.get("sub") or not email:
        raise GoogleSignInError("Google did not share the account ID and e-mail address.",
                                "invalid")
    verified = claims.get("email_verified") in (True, "true")
    name = str(claims.get("name") or " ".join(filter(None, (claims.get("given_name"),
                                                            claims.get("family_name")))))
    return GoogleProfile(sub=str(claims["sub"]), email=email, email_verified=verified,
                         name=name or email.split("@")[0], picture=claims.get("picture"))
