import unittest
from iam.client import ApiError, Client
from iam.jml import JML
from iam.salesforce import user_state

class FakeOkta:
    """In-memory model, not a simulation of vendor guarantees."""
    def __init__(self):
        self.users = {}
        self.writes = []
    def request(self, method, path, params=None, body=None):
        if method == "GET":
            if "/apps/" in path:
                u = self.users.get("u1")
                if u and u["status"] == "ACTIVE" and u["profile"]["department"] == "Sales":
                    return {"scope": "GROUP", "status": "ACTIVE"}, {}
                raise ApiError(404)
            if path.split("/")[-1] in self.users:
                return self.users[path.split("/")[-1]], {}
            raise ApiError(404)
        self.writes.append((method, path, params, body))
        if path == "/api/v1/users":
            u = {"id": "u1", "status": "STAGED", "profile": body["profile"]}
            self.users["u1"] = self.users[body["profile"]["login"]] = u
        elif path.endswith("deactivate"):
            self.users["u1"]["status"] = "DEPROVISIONED"
        else:
            self.users["u1"]["profile"].update(body["profile"])
        return None, {}
    def pages(self, path, params=None):
        if path.endswith("/groups"):
            u = self.users["u1"]
            return [{"id": "g1"}] if u["status"] == "ACTIVE" and u["profile"]["department"] == "Sales" else []
        return [{"published": "2026-12-06T00:00:00Z", "eventType": "test", "outcome": {"result": "SUCCESS"}, "actor": {"alternateId": "private"}, "debugContext": {"secret": "private"}}]

class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.api = FakeOkta()
        self.jml = JML(self.api, "a1", "g1", "test")
    def create(self):
        self.jml.join("test", "Lab", "Test", "lab@example.invalid", True)
        self.api.users["u1"]["status"] = "ACTIVE"
    def test_dry_run_no_write(self):
        self.jml.join("test", "Lab", "Test", "lab@example.invalid")
        self.jml.move("test", "Engineering")
        self.jml.leave("test")
        self.assertEqual(self.api.writes, [])
    def test_guard_blocks_other_users(self):
        with self.assertRaises(ValueError):
            self.jml.leave("admin", True)
        self.assertEqual(self.api.writes, [])
    def test_join_is_staged(self):
        self.jml.join("test", "Lab", "Test", "lab@example.invalid", True)
        self.assertEqual(self.api.users["u1"]["status"], "STAGED")
        self.assertEqual(self.api.writes[0][2], {"activate": "false"})
    def test_existing_user_cannot_be_overwritten(self):
        self.create()
        with self.assertRaises(ValueError):
            self.jml.join("test", "Lab", "Test", "lab@example.invalid", True)
        self.assertEqual(len(self.api.writes), 1)
    def test_move_and_reverse(self):
        self.create()
        self.assertTrue(self.jml.inspect("test")["salesforce_assigned"])
        self.jml.move("test", "Engineering", True)
        self.assertFalse(self.jml.inspect("test")["salesforce_assigned"])
        self.jml.move("test", "Sales", True)
        self.assertEqual(self.jml.inspect("test")["application_scope"], "GROUP")
    def test_move_no_change(self):
        self.create()
        self.jml.move("test", "Sales", True)
        self.assertEqual(len(self.api.writes), 1)
    def test_leaver_idempotent(self):
        self.create()
        self.jml.leave("test", True)
        self.assertEqual(self.jml.inspect("test")["status"], "DEPROVISIONED")
        self.assertFalse(self.jml.inspect("test")["salesforce_assigned"])
        self.jml.leave("test", True)
        self.assertEqual(len(self.api.writes), 2)
    def test_events_redact(self):
        self.create()
        result = list(self.jml.events("test", "start", "end"))[0]
        self.assertEqual(set(result), {"published", "type", "result"})
    def test_forbidden_not_treated_as_unassigned(self):
        self.create()
        original = self.api.request
        def denied(method, path, **kwargs):
            if "/apps/" in path:
                raise ApiError(403)
            return original(method, path, **kwargs)
        self.api.request = denied
        with self.assertRaises(ApiError):
            self.jml.inspect("test")

class SalesforceTests(unittest.TestCase):
    def test_query_checks_active_and_profile(self):
        class SF:
            def request(self, method, path, params):
                if method != "GET" or "WHERE Username" not in params["q"]:
                    raise AssertionError()
                return {"records": [{"Id": "private", "IsActive": False, "Profile": {"Name": "Standard User"}}]}, {}
        self.assertEqual(user_state(SF(), "v65.0", "test@example.invalid"),
                         {"exists": True, "active": False, "profile": "Standard User", "department": None})
    def test_query_injection_guard(self):
        with self.assertRaises(ValueError):
            user_state(None, "v65.0", "' OR true")
    def test_cross_origin_blocked(self):
        c = Client("https://example.invalid", "Bearer dummy")
        with self.assertRaises(ValueError):
            c._url("https://other.invalid/path")
    def test_invalid_origin(self):
        with self.assertRaises(ValueError):
            Client("http://example.invalid", "Bearer dummy")

if __name__ == "__main__":
    unittest.main()
