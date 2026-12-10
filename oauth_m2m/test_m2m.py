import base64
import io
import json
import os
import time
import unittest
import urllib.parse
from unittest.mock import MagicMock, patch
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from authorization import main as auth
from . import api, client

ISSUER = "https://example.test/oauth2/default"
CID = "service-test-id"


class TestServiceAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        self.addCleanup(patch.stopall)
        patch.dict(os.environ, {"OKTA_ISSUER": ISSUER, "OKTA_AUDIENCE": "api://default",
                                "OKTA_ALLOWED_CLIENT_IDS": CID + ",human-test-id",
                                "OKTA_M2M_CLIENT_ID": CID}).start()
        mock = patch.object(auth, "jwks_for").start()
        mock.return_value.get_signing_key_from_jwt.return_value.key = self.key.public_key()
        self.http = TestClient(api.app)
        self.addCleanup(self.http.close)

    def token(self, **changes):
        now = int(time.time())
        claims = {"iss": ISSUER, "aud": "api://default", "sub": CID, "cid": CID,
                  "iat": now, "exp": now + 300, "scp": ["automation.status", "automation.read"]}
        claims.update(changes)
        return jwt.encode(claims, self.key, algorithm="RS256", headers={"kid": "unit-test"})

    def request(self, method="GET", path="/api/service/jobs", **changes):
        return self.http.request(method, path, headers={"Authorization": "Bearer " + self.token(**changes)})

    def test_health(self):
        self.assertEqual(self.http.get("/health").status_code, 200)

    def test_no_token(self):
        self.assertEqual(self.http.get("/api/service/jobs").status_code, 401)

    def test_read(self):
        self.assertEqual(self.request().status_code, 200)

    def test_status(self):
        self.assertEqual(self.request(path="/api/service/status").status_code, 200)

    def test_write_denied(self):
        self.assertEqual(self.request("POST").status_code, 403)

    def test_write_scope_dry_run(self):
        self.assertEqual(self.request("POST", scp=["automation.write"]).status_code, 200)

    def test_missing_read_scope(self):
        self.assertEqual(self.request(scp=["automation.status"]).status_code, 403)

    def test_human_token_denied_even_if_allowlisted(self):
        self.assertEqual(self.request(cid="human-test-id", sub="alice", uid="user-id").status_code, 403)

    def test_user_bound_token_denied(self):
        self.assertEqual(self.request(uid="user-id").status_code, 403)

    def test_untrusted_client(self):
        self.assertEqual(self.request(cid="unknown-id").status_code, 401)

    def test_wrong_audience(self):
        self.assertEqual(self.request(aud="other-api").status_code, 401)

    def test_expired(self):
        self.assertEqual(self.request(exp=int(time.time()) - 1).status_code, 401)

    def test_wrong_issuer(self):
        self.assertEqual(self.request(iss="https://other.test/oauth2/default").status_code, 401)


class TestOAuthClient(unittest.TestCase):
    @patch.object(client, "opener")
    def test_token_request(self, op):
        response = MagicMock()
        response.__enter__.return_value = io.BytesIO(b'{"access_token":"test-token","token_type":"Bearer"}')
        op.return_value.open.return_value = response
        self.assertEqual(client.token_request(ISSUER, "id", "example-secret", "automation.read"), "test-token")
        req = op.return_value.open.call_args.args[0]
        self.assertEqual(req.full_url, ISSUER + "/v1/token")
        self.assertEqual(base64.b64decode(req.get_header("Authorization").split()[1]), b"id:example-secret")
        self.assertEqual(urllib.parse.parse_qs(req.data.decode()), {"grant_type":["client_credentials"], "scope":["automation.read"]})

    @patch.object(client, "opener")
    def test_bad_token_response(self, op):
        response = MagicMock()
        response.__enter__.return_value = io.BytesIO(b'{"access_token":"abc","token_type":"Basic"}')
        op.return_value.open.return_value = response
        with self.assertRaises(client.OAuthError):
            client.token_request(ISSUER, "id", "example-secret", "automation.read")

    def test_no_redirect(self):
        self.assertIsNone(client.NoRedirect().redirect_request(None,None,302,"",{},"https://other.test"))

    @patch.dict(os.environ, {"OKTA_ISSUER": "http://example.test/oauth2/default",
                             "OKTA_M2M_CLIENT_ID": CID}, clear=True)
    def test_https_required(self):
        with self.assertRaises(client.OAuthError):
            client.configuration()

    @patch.object(client, "opener")
    def test_api_header(self, op):
        response = MagicMock()
        response.__enter__.return_value.status = 200
        op.return_value.open.return_value = response
        self.assertEqual(client.call_api("GET", "/api/service/jobs", "test-token"), 200)
        req = op.return_value.open.call_args.args[0]
        self.assertEqual(req.get_header("Authorization"), "Bearer test-token")
        self.assertEqual(req.full_url, "http://127.0.0.1:8003/api/service/jobs")
