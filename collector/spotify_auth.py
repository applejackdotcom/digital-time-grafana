"""PKCE authorization helper for a local, single-user Spotify collector."""

from __future__ import annotations

import base64
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
from pathlib import Path
import secrets
import tempfile
from typing import Any, Callable
from urllib.parse import parse_qs, urlencode, urlparse
import webbrowser

from collector.http import request_form_json


AUTHORIZE_URL = "https://accounts.spotify.com/authorize"
TOKEN_URL = "https://accounts.spotify.com/api/token"
SCOPE = "user-read-recently-played"


def pkce_challenge(verifier: str) -> str:
    if not (43 <= len(verifier) <= 128):
        raise ValueError("PKCE verifier length must be between 43 and 128 characters")
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def build_authorization_url(client_id: str, redirect_uri: str, state: str, challenge: str) -> str:
    if not client_id or not state or not challenge:
        raise ValueError("Spotify client ID, state, and PKCE challenge are required")
    return AUTHORIZE_URL + "?" + urlencode(
        {
            "client_id": client_id,
            "response_type": "code",
            "redirect_uri": redirect_uri,
            "scope": SCOPE,
            "state": state,
            "code_challenge_method": "S256",
            "code_challenge": challenge,
        }
    )


def validate_redirect_uri(redirect_uri: str) -> tuple[str, int, str]:
    parsed = urlparse(redirect_uri)
    if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "::1"} or parsed.username or parsed.password:
        raise ValueError("Spotify redirect must use a loopback IP address over HTTP")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Spotify redirect port is invalid") from exc
    if port is None or not (1 <= port <= 65535) or not parsed.path:
        raise ValueError("Spotify redirect must include a valid port and callback path")
    if parsed.query or parsed.fragment:
        raise ValueError("Spotify redirect must not include a query or fragment")
    return parsed.hostname, port, parsed.path


def save_refresh_token(token: str, env_path: str | Path = ".env") -> None:
    """Update the local ignored dotenv file atomically without printing secrets."""
    if not token or "\n" in token or "\r" in token:
        raise ValueError("Spotify refresh token is invalid")
    path = Path(env_path)
    if path.exists():
        lines = path.read_text(encoding="utf-8").splitlines()
    else:
        lines = []
    output = []
    updated = False
    for line in lines:
        if line.startswith("SPOTIFY_REFRESH_TOKEN="):
            if not updated:
                output.append("SPOTIFY_REFRESH_TOKEN=" + token)
                updated = True
            continue
        output.append(line)
    if not updated:
        output.append("SPOTIFY_REFRESH_TOKEN=" + token)
    content = "\n".join(output) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=".spotify-env-", dir=str(path.parent))
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(content)
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
        os.chmod(path, 0o600)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def read_env_file(path: str | Path = ".env") -> dict[str, str]:
    """Read simple KEY=VALUE dotenv entries without exposing them to output."""
    env_path = Path(path)
    values: dict[str, str] = {}
    if not env_path.is_file():
        return values
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        value = value.strip()
        if value[:1] in {"'", '"'} and value[-1:] == value[:1]:
            value = value[1:-1]
        values[key] = value
    return values


def authorize_spotify(
    client_id: str,
    redirect_uri: str,
    *,
    env_path: str | Path = ".env",
    open_browser: Callable[[str], Any] = webbrowser.open,
    token_requester: Callable[..., Any] = request_form_json,
    timeout: int = 300,
    listen_host: str | None = None,
) -> None:
    """Run one local PKCE callback and persist only the refresh token."""
    host, port, callback_path = validate_redirect_uri(redirect_uri)
    verifier = secrets.token_urlsafe(64)
    state = secrets.token_urlsafe(24)
    challenge = pkce_challenge(verifier)
    auth_url = build_authorization_url(client_id, redirect_uri, state, challenge)
    result: dict[str, str] = {}

    class CallbackHandler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 - required by BaseHTTPRequestHandler
            parsed = urlparse(self.path)
            query = parse_qs(parsed.query)
            if parsed.path != callback_path:
                self.send_error(404)
                return
            if query.get("state", [None])[0] != state:
                result["error"] = "state_mismatch"
            elif query.get("error"):
                result["error"] = "authorization_denied"
            elif query.get("code", [None])[0]:
                result["code"] = query["code"][0]
            else:
                result["error"] = "missing_code"
            body = b"Spotify authorization received. You may close this tab."
            self.send_response(200 if "code" in result else 400)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, _format, *_args):
            # The callback URL contains a short-lived authorization code.
            return

    # Docker port forwarding requires binding all container interfaces while
    # the OAuth redirect itself remains pinned to the user's loopback address.
    server = HTTPServer((listen_host or host, port), CallbackHandler)
    server.timeout = timeout
    try:
        opened = open_browser(auth_url)
        if not opened:
            print("Open the Spotify authorization URL shown below in your browser:")
            print(auth_url)
        else:
            print("Waiting for Spotify authorization in the browser.")
        server.handle_request()
    finally:
        server.server_close()
    if result.get("error"):
        raise RuntimeError("Spotify authorization did not complete successfully")
    if not result.get("code"):
        raise RuntimeError("Spotify authorization timed out")
    token_payload = token_requester(
        TOKEN_URL,
        {
            "grant_type": "authorization_code",
            "code": result["code"],
            "redirect_uri": redirect_uri,
            "client_id": client_id,
            "code_verifier": verifier,
        },
    )
    refresh_token = token_payload.get("refresh_token") if isinstance(token_payload, dict) else None
    if not refresh_token:
        raise RuntimeError("Spotify authorization did not return a refresh token")
    save_refresh_token(str(refresh_token), env_path)
    print("Spotify authorization complete; refresh token saved to the local .env file.")
