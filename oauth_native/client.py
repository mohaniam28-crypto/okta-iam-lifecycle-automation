"""Interactive native OAuth client. Tokens are kept in process memory only."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

REDIRECT_URI = "http://127.0.0.1:8765/callback"
API_BASE = "http://127.0.0.1:8002"
DEFAULT_SCOPES = "openid profile email engineering.read"


class OAuthError(Exception):
    pass


def pkce_challenge(verifier):
    return base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode("ascii")).digest()
    ).decode("ascii").rstrip("=")


def authorization_url(issuer, client_id, scopes, state, verifier):
    return issuer + "/v1/authorize?" + urllib.parse.urlencode({
        "client_id": client_id,
        "response_type": "code",
        "redirect_uri": REDIRECT_URI,
        "scope": scopes,
        "state": state,
        "code_challenge": pkce_challenge(verifier),
        "code_challenge_method": "S256",
        "prompt": "login",
    })


def parse_callback(path, state):
    parts = urllib.parse.urlsplit(path)
    if parts.path != "/callback" or parts.scheme or parts.netloc:
        raise OAuthError("Unexpected callback path")
    params = urllib.parse.parse_qs(parts.query, keep_blank_values=True)
    states = params.get("state", [])
    if len(states) != 1 or not hmac.compare_digest(
        states[0].encode(), state.encode()
    ):
        raise OAuthError("Callback state mismatch")
    if "error" in params:
        raise OAuthError("Authorization was denied or failed")
    codes = params.get("code", [])
    if len(codes) != 1 or not codes[0]:
        raise OAuthError("Missing or ambiguous authorization code")
    return codes[0]


def receive_code(url, state, timeout=180):
    result = {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            status = 400
            message = b"Invalid OAuth callback. Return to the terminal."
            if self.headers.get("Host") != "127.0.0.1:8765":
                pass
            elif urllib.parse.urlsplit(self.path).path != "/callback":
                status = 404
            else:
                try:
                    result["code"] = parse_callback(self.path, state)
                    status = 200
                    message = b"Authorization received. Return to the terminal."
                except (OAuthError, ValueError):
                    message = b"Callback rejected. Return to the terminal or retry login."
            self.send_response(status)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(message)))
            self.end_headers()
            self.wfile.write(message)

    with HTTPServer(("127.0.0.1", 8765), Handler) as server:
        server.timeout = 1
        if not webbrowser.open(url):
            raise OAuthError("Could not launch the default browser")
        deadline = time.monotonic() + timeout
        while "code" not in result and time.monotonic() < deadline:
            server.handle_request()
        if "code" not in result:
            raise OAuthError("No valid callback received before timeout")
        return result["code"]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def make_opener():
    # Ignore proxy environment variables; do not transmit local API tokens via a proxy.
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


def exchange_code(issuer, client_id, code, verifier):
    data = urllib.parse.urlencode({
        "grant_type": "authorization_code",
        "client_id": client_id,
        "redirect_uri": REDIRECT_URI,
        "code": code,
        "code_verifier": verifier,
    }).encode("ascii")
    request = urllib.request.Request(
        issuer + "/v1/token", data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded",
                 "Accept": "application/json"},
        method="POST",
    )
    try:
        with make_opener().open(request, timeout=20) as response:
            payload = json.load(response)
    except urllib.error.HTTPError as exc:
        raise OAuthError(f"Token exchange failed (HTTP {exc.code})") from None
    except (ValueError, OSError):
        raise OAuthError("Token exchange failed") from None
    if not isinstance(payload, dict):
        raise OAuthError("Invalid token response")
    token = payload.get("access_token")
    if not isinstance(token, str) or not token or not token.isascii() or any(
        not (33 <= ord(c) <= 126) for c in token
    ) or str(payload.get("token_type", "")).lower() != "bearer":
        raise OAuthError("Invalid bearer token response")
    return token


def call_api(path, token):
    if path not in ("/api/profile", "/api/engineering", "/api/finance",
                    "/api/finance/sensitive"):
        raise OAuthError("Unexpected API path")
    request = urllib.request.Request(
        API_BASE + path, headers={"Authorization": "Bearer " + token,
                                 "Accept": "application/json"}
    )
    try:
        with make_opener().open(request, timeout=10) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as exc:
        try:
            body = json.load(exc)
        except ValueError:
            body = {"detail": "Non-JSON error"}
        return exc.code, body


def display_result(path, status, body):
    # Display only expected response fields; never dump arbitrary server content.
    allowed = ("username", "groups", "department", "job_title",
               "employee_number", "scopes", "message", "authorization", "detail")
    filtered = {k: body[k] for k in allowed if k in body} if isinstance(body, dict) else {}
    print(f"GET {path} -> {status}")
    print(json.dumps(filtered, indent=2, ensure_ascii=True))


def configuration():
    issuer = os.environ.get("OKTA_ISSUER", "").rstrip("/")
    client_id = os.environ.get("OKTA_NATIVE_CLIENT_ID", "").strip()
    scopes = os.environ.get("OKTA_NATIVE_SCOPES", DEFAULT_SCOPES).strip()
    parsed = urllib.parse.urlsplit(issuer)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username
            or parsed.password or parsed.query or parsed.fragment
            or not parsed.path.startswith("/oauth2/")
            or len(parsed.path.split("/")) != 3):
        raise OAuthError("Set OKTA_ISSUER to an HTTPS custom authorization server issuer")
    if not client_id or not scopes:
        raise OAuthError("Set OKTA_NATIVE_CLIENT_ID and nonempty scopes")
    return issuer, client_id, scopes


def main():
    try:
        issuer, client_id, scopes = configuration()
        state = secrets.token_urlsafe(32)
        verifier = secrets.token_urlsafe(64)
        print("Opening browser for Okta authorization. Sign in as your lab user.")
        code = receive_code(authorization_url(issuer, client_id, scopes, state, verifier), state)
        token = exchange_code(issuer, client_id, code, verifier)
        print("Access token acquired. Calling the local API; token is not printed.")
        for path in ("/api/profile", "/api/engineering", "/api/finance", "/api/finance/sensitive"):
            status, body = call_api(path, token)
            display_result(path, status, body)
        return 0
    except (OAuthError, OSError, ValueError) as exc:
        # Do not log exception internals, which may contain request details.
        message = str(exc) if isinstance(exc, OAuthError) else "Local network or configuration error"
        print(f"Native flow failed: {message}")
        return 1
    except KeyboardInterrupt:
        print("Native flow cancelled.")
        return 130
