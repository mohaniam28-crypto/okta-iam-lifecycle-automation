import unittest
from iam.jml import JML
from iam.verification import poll, cycle
from test_jml import FakeOkta

class Clock:
    def __init__(self): self.now = 0
    def __call__(self): return self.now
    def sleep(self, seconds): self.now += seconds

def sales_state(**kwargs):
    return dict(status="ACTIVE", department="Sales", sales_group=True,
                salesforce_assigned=True, assignment_status="PROVISIONED",
                application_scope="GROUP", sync_state="SYNCHRONIZED", linked=True,
                last_sync="timestamp", _external_id="private-id", **kwargs)

class Stub:
    def __init__(self, states): self.states = iter(states)
    def inspect(self, login, include_link=False): return next(self.states).copy()

def downstream():
    return {"exists": True, "active": True, "profile": "Standard User", "_id": "private-id"}

class VerifyTests(unittest.TestCase):
    def test_waits_for_synced_assignment(self):
        bad = sales_state()
        bad.update(assignment_status="STAGED", sync_state="OUT_OF_SYNC", linked=False, _external_id=None)
        c = Clock()
        result, _ = poll(Stub([bad, sales_state()]), "test", "sales", downstream,
                         timeout=10, clock=c, sleep=c.sleep)
        self.assertTrue(result["passed"])
        self.assertEqual(c.now, 5)
        self.assertNotIn("private-id", str(result))
    def test_timeout_blocks_staged(self):
        bad = sales_state()
        bad.update(assignment_status="STAGED", sync_state="OUT_OF_SYNC", linked=False)
        c = Clock()
        result, _ = poll(Stub([bad,bad]), "test", "sales", timeout=1, clock=c, sleep=c.sleep)
        self.assertFalse(result["passed"])
        self.assertFalse(result["checks"]["provisioning_complete"])
        self.assertEqual(result["verification"], "okta_only")
    def test_wrong_link_cannot_pass(self):
        c = Clock()
        def wrong(): return dict(downstream(), _id="other-id")
        result, _ = poll(Stub([sales_state(),sales_state()]), "test", "sales", wrong,
                         timeout=1, clock=c, sleep=c.sleep)
        self.assertFalse(result["checks"]["linked_account_matches"])
    def test_id_continuity(self):
        c = Clock()
        result, _ = poll(Stub([sales_state(),sales_state()]), "test", "sales", downstream,
                         timeout=1, original_id="different-id", clock=c, sleep=c.sleep)
        self.assertFalse(result["passed"])
        self.assertFalse(result["checks"]["same_salesforce_identity"])
    def test_leaver_ignores_retained_group_membership(self):
        state = sales_state()
        state.update(status="DEPROVISIONED", salesforce_assigned=False, linked=False,
                     application_scope=None, _external_id=None)
        result, _ = poll(Stub([state]), "test", "leaver", lambda: dict(downstream(),active=False))
        self.assertTrue(result["passed"])
    def test_cycle_stops_before_leaver_when_reverse_fails(self):
        class Driver:
            def __init__(self): self.actions = []
            def _guard(self,*args): return True
            def preflight(self,*args): return {"passed": True}
            def move(self,login,department,apply): self.actions.append(department)
            def leave(self,*args): self.actions.append("leave")
        driver = Driver()
        flags = iter([True,True,False])
        def verify(*args): return {"passed": next(flags)}, "private-id"
        result = cycle(driver,"test",downstream,verify=verify)
        self.assertFalse(result["passed"])
        self.assertEqual(driver.actions, ["Engineering","Sales"])
    def test_cycle_runs_leaver_only_after_all_gates(self):
        class Driver:
            def __init__(self): self.actions = []
            def _guard(self,*args): return True
            def preflight(self,*args): return {"passed": True}
            def move(self,login,department,apply): self.actions.append(department)
            def leave(self,*args): self.actions.append("leave")
        driver = Driver()
        calls = []
        def verify(*args):
            calls.append(args[-1])
            return {"passed": True}, "private-id"
        result = cycle(driver,"test",downstream,verify=verify)
        self.assertTrue(result["passed"])
        self.assertEqual(driver.actions, ["Engineering","Sales","leave"])
        self.assertEqual(calls, [None,"private-id","private-id","private-id"])
    def test_activation_guard(self):
        api = FakeOkta()
        jml = JML(api,"a","g","lab@example.invalid")
        with self.assertRaises(ValueError):
            jml.activate("other@example.invalid",True)
        self.assertEqual(api.writes,[])
    def test_activation_sends_email_without_printing_response(self):
        api = FakeOkta()
        jml = JML(api,"a","g","lab@example.invalid")
        jml.join("lab@example.invalid","Lab","Test","lab@example.invalid",True)
        def request(method,path,params=None,body=None):
            if method=="GET": return api.users["u1"],{}
            api.writes.append((method,path,params))
            return {"activationToken":"secret"},{}
        api.request=request
        result=jml.activate("lab@example.invalid",True)
        self.assertEqual(api.writes[-1],("POST","/api/v1/users/u1/lifecycle/activate",{"sendEmail":"true"}))
        self.assertNotIn("secret",str(result))
    def test_activation_refuses_wrong_email(self):
        api = FakeOkta()
        jml = JML(api,"a","g","lab@example.invalid")
        jml.join("lab@example.invalid","Lab","Test","wrong@example.invalid",True)
        # Fake user lookup uses unencoded keys; provide canonical fake response.
        api.users["lab%40example.invalid"] = api.users["u1"]
        with self.assertRaises(ValueError):
            jml.activate("lab@example.invalid",True)
        self.assertEqual(len(api.writes),1)
