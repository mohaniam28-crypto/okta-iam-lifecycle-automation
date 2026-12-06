import io
import unittest
from email.message import Message
from urllib.error import HTTPError
from iam.client import Client, ApiError

class Response:
    def __init__(self, data, headers=None):
        self.data, self.headers = data, headers or {}
    def __enter__(self): return self
    def __exit__(self, *_): pass
    def read(self): return self.data

class Opener:
    def __init__(self, items):
        self.items, self.calls = iter(items), []
    def open(self, req, timeout):
        self.calls.append(req)
        item = next(self.items)
        if isinstance(item, Exception): raise item
        return item

def err(status):
    h = Message()
    h["Retry-After"] = "1"
    return HTTPError("https://example.invalid", status, "error", h, io.BytesIO(b'{"errorCode":"E0000047"}'))

class ClientTests(unittest.TestCase):
    def test_retry_get(self):
        op = Opener([err(429), Response(b'{"ok":true}')])
        delays = []
        client = Client("https://example.invalid", "Bearer dummy", op, delays.append)
        self.assertTrue(client.request("GET", "/test")[0]["ok"])
        self.assertEqual(delays, [1])
    def test_no_write_retry(self):
        op = Opener([err(503)])
        client = Client("https://example.invalid", "Bearer dummy", op)
        with self.assertRaises(ApiError):
            client.request("POST", "/test", body={})
        self.assertEqual(len(op.calls), 1)
    def test_pagination(self):
        op = Opener([Response(b'[1]', {"Link": '<https://example.invalid/test?after=1>; rel="next"'}), Response(b'[2]')])
        self.assertEqual(list(Client("https://example.invalid", "Bearer dummy", op).pages("/test")), [1, 2])
    def test_pagination_rejects_untrusted_host(self):
        op = Opener([Response(b'[1]', {"Link": '<https://other.invalid/test>; rel="next"'})])
        with self.assertRaises(ValueError):
            list(Client("https://example.invalid", "Bearer dummy", op).pages("/test"))
        self.assertEqual(len(op.calls), 1)
