"""Offline signed JWT + FastAPI tests; no live Okta requests or stored keys."""
import os
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from jwt.exceptions import PyJWKClientConnectionError, PyJWKClientError

from authorization import main

ISSUER = "https://identity.example.test/oauth2/default"
AUDIENCE = "api://default"
CLIENT = "lab-web-client"
FINANCE = "/api/finance"
ENGINEERING = "/api/engineering"
SENSITIVE = "/api/finance/sensitive"

class TestAuthorization(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.other = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        env = patch.dict(os.environ, {"OKTA_ISSUER": ISSUER, "OKTA_AUDIENCE": AUDIENCE,
                                      "OKTA_ALLOWED_CLIENT_IDS": CLIENT})
        env.start()
        self.addCleanup(env.stop)
        # Only replace the remote JWKS lookup. jwt.decode still verifies signatures.
        class FakeKeys:
            def get_signing_key_from_jwt(inner, token):
                if jwt.get_unverified_header(token).get("kid") != "lab-key":
                    raise PyJWKClientError("Unknown signing key")
                return SimpleNamespace(key=self.key.public_key())
        self.keys = patch.object(main, "jwks_for", return_value=FakeKeys())
        self.keys.start()
        self.addCleanup(self.keys.stop)
        self.client = TestClient(main.app)
        self.addCleanup(self.client.close)

    def token(self, changes=None, omit=(), key=None, kid="lab-key"):
        now = int(time.time())
        claims = {"iss": ISSUER, "aud": AUDIENCE, "sub": "alice@example.test",
                  "iat": now - 10, "exp": now + 300, "cid": CLIENT,
                  "scp": ["finance.read"], "groups": ["LAB_Finance"],
                  "department": "Finance", "job_title": "Senior Financial Analyst",
                  "employee_number": "EMP1001"}
        claims.update(changes or {})
        for name in omit:
            claims.pop(name, None)
        return jwt.encode(claims, key or self.key, algorithm="RS256", headers={"kid": kid})

    def get(self, path, token=None, expected=200):
        headers = {"Authorization": "Bearer " + token} if token else {}
        r = self.client.get(path, headers=headers)
        self.assertEqual(r.status_code, expected, r.text)
        return r

    def test_health(self):
        self.assertEqual(self.get("/health").json(), {"status": "healthy"})
    def test_profile(self):
        self.assertEqual(self.get("/api/profile", self.token()).json()["department"], "Finance")
    def test_valid_finance(self):
        self.get(FINANCE, self.token())
    def test_combined_allow(self):
        self.get(SENSITIVE, self.token())
    def test_missing_token(self):
        r = self.get(FINANCE, expected=401)
        self.assertEqual(r.headers["WWW-Authenticate"], "Bearer")
    def test_wrong_scheme(self):
        self.assertEqual(self.client.get(FINANCE, headers={"Authorization": "Basic x"}).status_code, 401)
    def test_malformed_token(self):
        self.get(FINANCE, "not-a-jwt", 401)
    def test_wrong_signature(self):
        self.get(FINANCE, self.token(key=self.other), 401)
    def test_none_algorithm(self):
        self.get(FINANCE, jwt.encode({"sub": "alice"}, key=None, algorithm="none"), 401)
    def test_expired_token(self):
        now = int(time.time())
        self.get(FINANCE, self.token({"iat": now-300, "exp": now-5}), 401)
    def test_future_not_before(self):
        self.get(FINANCE, self.token({"nbf": int(time.time())+300}), 401)
    def test_future_issued_at(self):
        self.get(FINANCE, self.token({"iat": int(time.time())+300}), 401)
    def test_malformed_numeric_date(self):
        for value in (None, [], True, str(int(time.time())+300)):
            with self.subTest(value=value):
                self.get(FINANCE, self.token({"exp": value}), 401)
    def test_wrong_issuer(self):
        self.get(FINANCE, self.token({"iss": "https://other.example.test/oauth2/default"}), 401)
    def test_wrong_audience(self):
        self.get(FINANCE, self.token({"aud": "api://other"}), 401)
    def test_wrong_client(self):
        self.get(FINANCE, self.token({"cid": "unapproved-client"}), 401)
    def test_missing_required_claim(self):
        for claim in ("exp", "iat", "iss", "aud", "sub", "scp", "cid"):
            with self.subTest(claim=claim):
                self.get(FINANCE, self.token(omit=(claim,)), 401)
    def test_id_token_rejected(self):
        self.get(FINANCE, self.token({"aud": CLIENT}, omit=("scp","cid")), 401)
        self.get(FINANCE, self.token(omit=("scp","cid")), 401)
    def test_malformed_scope_claim(self):
        for scp in ("finance.read", [123], [""], []):
            with self.subTest(scp=scp):
                self.get(FINANCE, self.token({"scp": scp}), 401)
    def test_missing_required_scope(self):
        r = self.get(FINANCE, self.token({"scp": ["openid"]}), 403)
        self.assertIn("insufficient_scope", r.headers["WWW-Authenticate"])
    def test_wrong_group(self):
        self.get(FINANCE, self.token({"groups": ["LAB_Engineering"]}), 403)
    def test_malformed_group(self):
        self.get(FINANCE, self.token({"groups": "LAB_Finance"}), 403)
    def test_missing_group(self):
        self.get(FINANCE, self.token(omit=("groups",)), 403)
    def test_wrong_department(self):
        self.get(SENSITIVE, self.token({"department": "Engineering"}), 403)
    def test_wrong_title(self):
        self.get(SENSITIVE, self.token({"job_title": "Financial Analyst"}), 403)
    def test_missing_abac_attributes(self):
        self.get(SENSITIVE, self.token(omit=("department", "job_title")), 403)
    def test_engineering_allow(self):
        self.get(ENGINEERING, self.token({"groups": ["LAB_Engineering"],
                                         "scp": ["engineering.read"], "department": "Engineering"}))
    def test_mover_fresh_token(self):
        old = self.token()
        moved = self.token({"groups": ["LAB_Engineering"], "scp": ["engineering.read"],
                            "department": "Engineering", "job_title": "Software Engineer"})
        self.get(FINANCE, old)
        self.get(ENGINEERING, old, 403)
        self.get(FINANCE, moved, 403)
        self.get(SENSITIVE, moved, 403)
        self.get(ENGINEERING, moved)
        # Locally validated JWTs do not change when the directory changes.
        self.get(FINANCE, old)
    def test_unknown_kid(self):
        self.get(FINANCE, self.token(kid="unknown"), 401)
    def test_jwks_connection_failure(self):
        with patch.object(main, "jwks_for", side_effect=PyJWKClientConnectionError("outage")):
            self.get(FINANCE, self.token(), 503)
    def test_missing_configuration(self):
        with patch.dict(os.environ, {"OKTA_ALLOWED_CLIENT_IDS": ""}):
            self.get(FINANCE, self.token(), 503)
    def test_wrong_issuer_configuration(self):
        with patch.dict(os.environ, {"OKTA_ISSUER": "https://identity.example.test"}):
            self.get(FINANCE, self.token(), 503)

if __name__ == "__main__":
    unittest.main()
