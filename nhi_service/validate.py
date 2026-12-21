"""Read-only, opt-in live checks for an Okta OAuth service identity."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import time
import uuid
from urllib.parse import urlsplit

import jwt
import requests
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm

ASSERTION_TYPE = "urn:ietf:params:oauth:client-assertion-type:jwt-bearer"
SCOPE = "okta.users.read"


def new_key(size=2048):
    return rsa.generate_private_key(public_exponent=65537, key_size=size)


def public_jwk(key):
    return json.loads(RSAAlgorithm.to_jwk(key.public_key()))


def generate_keys(directory, kid):
    directory = Path(directory).expanduser().resolve()
    # Credentials belong outside the Git checkout.
    for parent in (directory, *directory.parents):
        if (parent / ".git").exists():
            raise ValueError("Choose a key directory outside the Git checkout.")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if (directory / "private_key.pem").exists() or (directory / "public_key.json").exists():
        raise FileExistsError("Existing key files will not be overwritten.")
    os.chmod(directory, 0o700)
    key = new_key(4096)
    fd = os.open(directory / "private_key.pem", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(key.private_bytes(serialization.Encoding.PEM,
                                       serialization.PrivateFormat.PKCS8,
                                       serialization.NoEncryption()))
    jwk = public_jwk(key)
    jwk.update(kid=kid, use="sig", alg="RS256")
    with (directory / "public_key.json").open("x") as handle:
        json.dump(jwk, handle, indent=2)
    print("Keys generated. Register only public_key.json in Okta.")


class Service:
    def __init__(self):
        self.domain = os.environ["OKTA_DOMAIN"].rstrip("/")
        parsed = urlsplit(self.domain)
        if parsed.scheme != "https" or not parsed.hostname or parsed.path or parsed.query or parsed.fragment or parsed.username or parsed.password:
            raise ValueError("OKTA_DOMAIN must be an HTTPS origin.")
        self.token_url = self.domain + "/oauth2/v1/token"
        self.client_id = os.environ["OKTA_CLIENT_ID"]
        self.kid = os.environ["OKTA_KEY_ID"]
        self.private = Path(os.environ["OKTA_PRIVATE_KEY"]).expanduser().read_bytes()
        self.proof_key = new_key()
        self.nonce = None

    def assertion(self, expired=False, wrong=False):
        now = int(time.time())
        return jwt.encode(
            {"iss": self.client_id, "sub": self.client_id, "aud": self.token_url,
             "iat": now - 600 if expired else now,
             "exp": now - 300 if expired else now + 300, "jti": str(uuid.uuid4())},
            new_key() if wrong else self.private, algorithm="RS256",
            headers={"kid": self.kid})

    def proof(self, method, url, token=None, nonce=None):
        claims = {"htm": method, "htu": url, "iat": int(time.time()), "jti": str(uuid.uuid4())}
        if nonce:
            claims["nonce"] = nonce
        if token:
            claims["ath"] = base64.urlsafe_b64encode(hashlib.sha256(token.encode()).digest()).decode().rstrip("=")
        return jwt.encode(claims, self.proof_key, algorithm="RS256",
                          headers={"typ": "dpop+jwt", "jwk": public_jwk(self.proof_key)})

    def token_request(self, scope=SCOPE, expired=False, wrong=False):
        def send():
            return requests.post(self.token_url, data={
                "grant_type": "client_credentials", "scope": scope,
                "client_assertion_type": ASSERTION_TYPE,
                "client_assertion": self.assertion(expired, wrong)},
                headers={"DPoP": self.proof("POST", self.token_url, nonce=self.nonce)},
                timeout=30, allow_redirects=False)
        result = send()
        challenge = result.headers.get("DPoP-Nonce")
        if result.status_code == 400 and challenge:
            self.nonce = challenge
            result = send()
        return result

    def get(self, path, token, proof=True):
        url = self.domain + path
        headers = {"Authorization": "DPoP " + token, "Accept": "application/json"}
        if proof:
            headers["DPoP"] = self.proof("GET", url, token=token)
        return requests.get(url, headers=headers, timeout=30, allow_redirects=False)


def error_fields(response):
    try:
        data = response.json()
    except ValueError:
        return ""
    return " ".join(str(data.get(field, "")) for field in ("error", "error_description", "errorCode")).strip()


def run():
    service = Service()
    allowed = os.environ["OKTA_IN_SCOPE_USER_ID"]
    denied = os.environ["OKTA_OUT_OF_SCOPE_USER_ID"]
    if allowed == denied or any(not re.fullmatch(r"00u[A-Za-z0-9]+", item) for item in (allowed, denied)):
        raise ValueError("Supply two distinct, independently verified Okta user IDs.")
    results = []

    def check(name, success, detail=""):
        results.append(bool(success))
        print(f"{'PASS' if success else 'FAIL'}: {name} {detail}")

    response = service.token_request()
    check("Token issuance", response.status_code == 200, f"HTTP {response.status_code}")
    if response.status_code != 200:
        return 1
    check("DPoP nonce", bool(service.nonce))
    data = response.json()
    token = data["access_token"]
    check("DPoP token and read scope", data.get("token_type", "").lower() == "dpop"
          and SCOPE in data.get("scope", "").split())
    if data.get("token_type", "").lower() != "dpop":
        return 1
    print("Token lifetime (seconds):", data.get("expires_in"))
    listed = service.get("/api/v1/users", token)
    if listed.status_code == 200:
        users = listed.json()
        ids = {u["id"] for u in users}
        check("Scoped first-page listing", ids == {allowed} and "next" not in listed.links,
              f"HTTP 200, visible count {len(users)}")
    else:
        check("Scoped listing", False, f"HTTP {listed.status_code}")
    for name, uid, expected in (("In-scope user", allowed, {200}), ("Out-of-scope user", denied, {403,404})):
        response = service.get("/api/v1/users/" + uid, token)
        check(name, response.status_code in expected, f"HTTP {response.status_code}")
    response = service.get("/api/v1/users/" + allowed, token, proof=False)
    check("Missing DPoP proof", response.status_code in {400,401,403}, f"HTTP {response.status_code}")
    for name, scope, expired, wrong, statuses, reason in (
        ("Ungranted write scope", "okta.users.manage", False, False, {400,401,403}, "scope"),
        ("Expired assertion", SCOPE, True, False, {400,401}, "expired"),
        ("Invalid signature", SCOPE, False, True, {400,401}, "signature"),
    ):
        response = service.token_request(scope, expired, wrong)
        check(name, response.status_code in statuses and reason in error_fields(response).lower(),
              f"HTTP {response.status_code}")
    print(f"{sum(results)}/{len(results)} automated checks passed.")
    return 0 if all(results) else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    keys = sub.add_parser("generate-keys")
    keys.add_argument("--directory", default="~/.okta-nhi")
    keys.add_argument("--kid", default="lab-nhi-key-001")
    sub.add_parser("run")
    args = parser.parse_args()
    if args.mode == "generate-keys":
        generate_keys(args.directory, args.kid)
    else:
        raise SystemExit(run())
