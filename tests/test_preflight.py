import unittest
from iam.client import ApiError
from iam.jml import JML
from iam.salesforce import user_state
from iam.verification import cycle


class GroupAPI:
    def __init__(self, assignment=None, error=None):
        self.assignment, self.error, self.calls = assignment, error, []

    def request(self, method, path, params=None, body=None):
        self.calls.append((method, path))
        if self.error:
            raise ApiError(self.error)
        return self.assignment, {}


class PreflightTests(unittest.TestCase):
    def test_group_profile_matches(self):
        api = GroupAPI({"profile": {"profile": "Standard User"}})
        self.assertTrue(JML(api, "a", "g").preflight()["passed"])
        self.assertEqual(api.calls, [("GET", "/api/v1/apps/a/groups/g")])

    def test_blank_profile_stops_cycle_before_poll_or_write(self):
        for value in (None, "", " ", [], "Not mapped"):
            with self.subTest(value=value):
                api = GroupAPI({"profile": {"profile": value}})
                jml = JML(api, "a", "g", "test")
                result = cycle(jml, "test", lambda: self.fail("Unexpected query"))
                self.assertFalse(result["passed"])
                self.assertEqual(result["steps"], [])
                self.assertEqual(len(api.calls), 1)
                self.assertEqual(api.calls[0][0], "GET")

    def test_missing_group_assignment_is_failure(self):
        result = JML(GroupAPI(error=404), "a", "g").preflight()
        self.assertFalse(result["checks"]["group_assignment_exists"])

    def test_permission_failure_is_not_treated_as_missing(self):
        with self.assertRaises(ApiError):
            JML(GroupAPI(error=403), "a", "g").preflight()

    def test_wrong_profile_not_disclosed(self):
        result = JML(GroupAPI({"profile": {"profile": "private-profile"}}), "a", "g").preflight()
        self.assertFalse(result["passed"])
        self.assertNotIn("private-profile", str(result))

    def test_expected_reference_supported(self):
        jml = JML(GroupAPI({"profile": {"profile": "example-ref"}}), "a", "g")
        self.assertTrue(jml.preflight("example-ref")["passed"])

    def test_version_normalization(self):
        class SF:
            def request(self, method, path, params):
                if path != "/services/data/v65.0/query":
                    raise AssertionError(path)
                return {"records": []}, {}
        for version in ("v65.0", "65.0"):
            self.assertEqual(user_state(SF(), version, "lab@example.invalid"), {"exists": False})

    def test_malformed_version_rejected(self):
        with self.assertRaises(ValueError):
            user_state(None, "v65.0/other", "lab@example.invalid")
