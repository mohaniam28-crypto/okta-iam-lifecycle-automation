import os
import tempfile
import unittest
from fastapi.testclient import TestClient
from scim_service.main import app, CORE, MSG

class TestSCIM(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        os.environ["SCIM_DB"] = self.directory.name + "/users.db"
        os.environ["SCIM_BEARER_TOKEN"] = "test-only-token-not-for-real-use-123"
        self.client = TestClient(app)
        self.headers = {"Authorization":"Bearer "+os.environ["SCIM_BEARER_TOKEN"]}
        self.path = "/scim/v2/Users"
        self.data = {"schemas":[CORE],"userName":"scim.test@corp.example.test","active":True,
                     "name":{"givenName":"SCIM","familyName":"Test"}}
    def tearDown(self):
        self.client.close()
        self.directory.cleanup()
    def create(self):
        r = self.client.post(self.path,headers=self.headers,json=self.data)
        self.assertEqual(r.status_code,201)
        return r.json()
    def test_auth(self):
        self.assertEqual(self.client.get(self.path).status_code,401)
        self.assertEqual(self.client.get(self.path,headers={"Authorization":"Bearer wrong"}).status_code,401)
    def test_lifecycle(self):
        user = self.create()
        url = self.path+"/"+user["id"]
        self.assertEqual(self.client.get(url,headers=self.headers).json()["id"],user["id"])
        d = dict(self.data, title="Senior Analyst")
        r = self.client.put(url,headers=self.headers,json=d)
        self.assertEqual(r.json()["title"],"Senior Analyst")
        for active in (False,True):
            r = self.client.patch(url,headers=self.headers,json={"schemas":[MSG+"PatchOp"],"Operations":[{"op":"replace","path":"active","value":active}]})
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.json()["active"],active)
        self.assertEqual(self.client.put(url,headers=self.headers,json=dict(d,active=False)).json()["active"],False)
    def test_duplicate(self):
        self.create()
        r = self.client.post(self.path,headers=self.headers,json=dict(self.data,userName=self.data["userName"].upper()))
        self.assertEqual(r.status_code,409)
    def test_filter_pagination(self):
        self.create()
        for name,total in [(self.data["userName"],1),("missing",0)]:
            r=self.client.get(self.path,headers=self.headers,params={"filter":f'userName eq "{name}"',"startIndex":1,"count":2})
            self.assertEqual(r.json()["totalResults"],total)
            self.assertEqual(len(r.json()["Resources"]),total)
        self.assertEqual(self.client.get(self.path,headers=self.headers,params={"count":0}).json()["itemsPerPage"],0)
    def test_invalid(self):
        self.assertEqual(self.client.post(self.path,headers=self.headers,json={}).status_code,400)
        self.assertEqual(self.client.get(self.path+"/missing",headers=self.headers).status_code,404)
        self.assertEqual(self.client.get(self.path,headers=self.headers,params={"filter":"bad"}).status_code,400)

if __name__ == "__main__":
    unittest.main()
