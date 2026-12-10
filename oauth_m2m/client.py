"""Confidential OAuth client for the dedicated local resource API."""
import base64
import getpass
import json
import os
import urllib.error
import urllib.parse
import urllib.request


class OAuthError(Exception):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def opener():
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


def configuration():
    issuer = os.getenv("OKTA_ISSUER", "").rstrip("/")
    cid = os.getenv("OKTA_M2M_CLIENT_ID", "").strip()
    scopes = os.getenv("OKTA_M2M_SCOPES", "automation.status automation.read").strip()
    p = urllib.parse.urlsplit(issuer)
    if (p.scheme != "https" or not p.hostname or p.username or p.password
            or p.query or p.fragment or not p.path.startswith("/oauth2/")
            or len(p.path.split("/")) != 3 or not p.path.split("/")[-1]
            or not cid or not scopes):
        raise OAuthError("Configure HTTPS custom issuer, client ID and scopes")
    return issuer, cid, scopes


def token_request(issuer, cid, secret, scopes):
    # OAuth HTTP Basic: form-encode client credentials before joining.
    credentials = ":".join(urllib.parse.quote_plus(x, safe="") for x in (cid, secret))
    basic = base64.b64encode(credentials.encode("ascii")).decode("ascii")
    request = urllib.request.Request(
        issuer + "/v1/token",
        data=urllib.parse.urlencode({"grant_type": "client_credentials", "scope": scopes}).encode(),
        headers={"Authorization": "Basic " + basic,
                 "Content-Type": "application/x-www-form-urlencoded",
                 "Accept": "application/json"},
        method="POST",
    )
    try:
        with opener().open(request, timeout=20) as response:
            body = json.load(response)
    except urllib.error.HTTPError as exc:
        # Don't print the raw response or credential-bearing request.
        raise OAuthError(f"Token request rejected (HTTP {exc.code})") from None
    except (OSError, ValueError):
        raise OAuthError("Token request failed") from None
    if not isinstance(body, dict):
        raise OAuthError("Invalid token response")
    token = body.get("access_token")
    if (not isinstance(token, str) or not token or
            any(not 33 <= ord(c) <= 126 for c in token)
            or str(body.get("token_type", "")).lower() != "bearer"):
        raise OAuthError("Invalid bearer token response")
    return token


ENDPOINTS = (("GET", "/api/service/status"), ("GET", "/api/service/jobs"),
             ("POST", "/api/service/jobs"))


def call_api(method, path, token):
    if (method, path) not in ENDPOINTS:
        raise OAuthError("Unexpected API endpoint")
    request = urllib.request.Request(
        "http://127.0.0.1:8003" + path, method=method,
        headers={"Authorization": "Bearer " + token, "Accept": "application/json"})
    try:
        with opener().open(request, timeout=10) as response:
            return response.status
    except urllib.error.HTTPError as exc:
        return exc.code


def main():
    try:
        issuer, cid, scopes = configuration()
        secret = getpass.getpass("Service client secret (hidden): ")
        if not secret:
            raise OAuthError("Client secret required")
        token = token_request(issuer, cid, secret, scopes)
        del secret
        print("Service access token acquired (not printed).")
        for method, path in ENDPOINTS:
            print(f"{method} {path} -> {call_api(method, path, token)}")
        return 0
    except (OAuthError, OSError, ValueError) as exc:
        print(str(exc) if isinstance(exc, OAuthError) else "Network or configuration error")
        return 1
    except KeyboardInterrupt:
        return 130
