import io
import json
import os
import unittest
import urllib.error
import urllib.parse
from unittest.mock import patch, MagicMock
from . import client


class TestNative(unittest.TestCase):
    def test_rfc_pkce(self):
        self.assertEqual(client.pkce_challenge("dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"),
                         "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM")

    def test_authorize_parameters(self):
        url = client.authorization_url("https://example.test/oauth2/default", "native",
                                       "openid engineering.read", "s", "v")
        p = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        self.assertEqual(p["redirect_uri"], [client.REDIRECT_URI])
        self.assertEqual(p["response_type"], ["code"])
        self.assertEqual(p["code_challenge_method"], ["S256"])
        self.assertEqual(p["code_challenge"], [client.pkce_challenge("v")])
        self.assertNotIn("client_secret", p)
        self.assertEqual(p["state"], ["s"])

    def test_callback_valid(self):
        self.assertEqual(client.parse_callback("/callback?state=s&code=c", "s"), "c")

    def test_callback_wrong_state(self):
        with self.assertRaises(client.OAuthError):
            client.parse_callback("/callback?state=x&code=c", "s")

    def test_callback_duplicates(self):
        for query in ("state=s&state=s&code=c", "state=s&code=c&code=d", "state=s&code="):
            with self.subTest(query=query), self.assertRaises(client.OAuthError):
                client.parse_callback("/callback?" + query, "s")

    def test_callback_wrong_path(self):
        with self.assertRaises(client.OAuthError):
            client.parse_callback("/other?state=s&code=c", "s")

    def test_callback_denied(self):
        with self.assertRaises(client.OAuthError):
            client.parse_callback("/callback?state=s&error=access_denied", "s")

    @patch.object(client, "make_opener")
    def test_token_exchange(self, opener):
        response = MagicMock()
        response.__enter__.return_value = io.BytesIO(json.dumps(
            {"access_token": "test-token", "token_type": "Bearer"}).encode())
        opener.return_value.open.return_value = response
        self.assertEqual(client.exchange_code("https://example.test/oauth2/default", "native", "c", "v"),
                         "test-token")
        req = opener.return_value.open.call_args.args[0]
        form = urllib.parse.parse_qs(req.data.decode())
        self.assertEqual(form["code_verifier"], ["v"])
        self.assertEqual(form["grant_type"], ["authorization_code"])
        self.assertNotIn("client_secret", form)

    @patch.object(client, "make_opener")
    def test_token_exchange_rejects_invalid(self, opener):
        for payload in ({"access_token": "x", "token_type": "Basic"},
                        {"access_token": "", "token_type": "Bearer"},
                        {"access_token": "x\r\n", "token_type": "Bearer"}):
            response = MagicMock()
            response.__enter__.return_value = io.BytesIO(json.dumps(payload).encode())
            opener.return_value.open.return_value = response
            with self.subTest(payload=payload), self.assertRaises(client.OAuthError):
                client.exchange_code("https://example.test/oauth2/default", "native", "c", "v")

    def test_redirect_blocked(self):
        self.assertIsNone(client.NoRedirect().redirect_request(None, None, 302, "", {}, "https://other.test"))

    @patch.object(client, "make_opener")
    def test_api_bearer_header(self, opener):
        response = MagicMock()
        data = io.BytesIO(b'{"message":"ok"}')
        data.status = 200
        response.__enter__.return_value = data
        opener.return_value.open.return_value = response
        self.assertEqual(client.call_api("/api/engineering", "test-token"), (200, {"message": "ok"}))
        req = opener.return_value.open.call_args.args[0]
        self.assertEqual(req.get_header("Authorization"), "Bearer test-token")
        self.assertEqual(req.full_url, "http://127.0.0.1:8002/api/engineering")

    @patch.dict(os.environ, {"OKTA_ISSUER": "http://example.test/oauth2/default",
                             "OKTA_NATIVE_CLIENT_ID": "native"}, clear=True)
    def test_reject_insecure_issuer(self):
        with self.assertRaises(client.OAuthError):
            client.configuration()


if __name__ == "__main__":
    unittest.main()
