"""Isolated local tests (also collected by pytest). Never use the live DB."""
import os
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from scim_service.main import app, CORE, GROUP, MSG, ENTERPRISE

class TestGroups(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env = patch.dict(os.environ, {"SCIM_DB": self.tmp.name+"/lab.db",
            "SCIM_BEARER_TOKEN":"isolated-test-token-never-use-in-production",
            "SCIM_PUBLIC_BASE_URL":"https://scim.example.test/scim/v2"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.h = {"Authorization":"Bearer "+os.environ["SCIM_BEARER_TOKEN"]}
        self.users = "/scim/v2/Users"
        self.groups = "/scim/v2/Groups"

    def req(self, method, path, **kw):
        return self.client.request(method,path,headers=self.h,**kw)

    def user(self, name):
        r=self.req("POST",self.users,json={"schemas":[CORE],"userName":name+"@example.test",
            "active":True,"externalId":"okta-"+name,ENTERPRISE:{"department":"Finance"}})
        self.assertEqual(r.status_code,201,r.text)
        return r.json()

    def group(self,name="PUSH_FINANCE",members=None):
        r=self.req("POST",self.groups,json={"schemas":[GROUP],"displayName":name,"members":members or []})
        self.assertEqual(r.status_code,201,r.text)
        return r.json()

    def patch(self,path,*ops):
        return self.req("PATCH",path,json={"schemas":[MSG+"PatchOp"],"Operations":list(ops)})

    def test_group_create_filter_and_paginate(self):
        g=self.group()
        self.group("PUSH_ENGINEERING")
        r=self.req("GET",self.groups,params={"filter":'displayName eq "push_finance"'})
        self.assertEqual(r.json()["totalResults"],1)
        self.assertEqual(r.json()["Resources"][0]["id"],g["id"])
        first=self.req("GET",self.groups,params={"startIndex":1,"count":1}).json()
        second=self.req("GET",self.groups,params={"startIndex":2,"count":1}).json()
        self.assertEqual(first["totalResults"],2)
        self.assertNotEqual(first["Resources"][0]["id"],second["Resources"][0]["id"])
        self.assertEqual(self.req("GET",self.groups,params={"count":0}).json()["itemsPerPage"],0)
        self.assertEqual(self.req("GET",self.groups,params={"excludedAttributes":"members"}).json()["Resources"][0].get("members"),None)
        self.assertEqual(g["meta"]["location"],"https://scim.example.test/scim/v2/Groups/"+g["id"])

    def test_group_duplicate_and_invalid(self):
        self.group()
        self.assertEqual(self.req("POST",self.groups,json={"displayName":"push_finance"}).status_code,409)
        self.assertEqual(self.req("POST",self.groups,json={"displayName":""}).status_code,400)
        self.assertEqual(self.req("GET",self.groups,params={"filter":"bad"}).json()["scimType"],"invalidFilter")
        self.assertEqual(self.req("GET",self.groups+"/unknown").status_code,404)
        self.assertEqual(self.req("POST",self.groups,json={"displayName":"BAD","members":[{"value":"not-a-user"}]}).status_code,400)

    def test_okta_membership_patch_and_retry(self):
        a,b=self.user("a"),self.user("b")
        g=self.group(members=[{"value":a["id"]}])
        p=self.groups+"/"+g["id"]
        add={"op":"add","path":"members","value":[{"value":b["id"]}]}
        for _ in range(2):
            r=self.patch(p,add)
            self.assertEqual(r.status_code,200,r.text)
            self.assertEqual(len(r.json()["members"]),2)
        remove={"op":"remove","path":'members[value eq "'+a["id"]+'"]'}
        for _ in range(2):
            r=self.patch(p,remove)
            self.assertEqual(r.status_code,200,r.text)
            self.assertEqual([m["value"] for m in r.json()["members"]],[b["id"]])
        r=self.patch(p,{"op":"replace","path":"members","value":[]})
        self.assertEqual(r.json()["members"],[])

    def test_rename_pathless_and_put(self):
        a=self.user("a")
        g=self.group(members=[{"value":a["id"]}])
        p=self.groups+"/"+g["id"]
        r=self.patch(p,{"op":"replace","value":{"id":g["id"],"displayName":"NEW"}})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()["displayName"],"NEW")
        self.assertEqual(len(r.json()["members"]),1)
        r=self.req("PUT",p,json={"displayName":"NEWER","members":[]})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()["id"],g["id"])
        self.assertEqual(r.json()["meta"]["created"],g["meta"]["created"])
        self.assertEqual(r.json()["members"],[])

    def test_failed_patch_is_atomic(self):
        g=self.group()
        p=self.groups+"/"+g["id"]
        r=self.patch(p,{"op":"replace","path":"displayName","value":"NEW"},
                     {"op":"add","path":"members","value":[{"value":"missing"}]})
        self.assertEqual(r.status_code,400,r.text)
        self.assertEqual(self.req("GET",p).json()["displayName"],g["displayName"])

    def test_group_delete_preserves_user(self):
        a=self.user("a")
        g=self.group(members=[{"value":a["id"]}])
        p=self.groups+"/"+g["id"]
        r=self.req("DELETE",p)
        self.assertEqual(r.status_code,204)
        self.assertEqual(r.content,b"")
        self.assertEqual(self.req("GET",p).status_code,404)
        self.assertEqual(self.req("GET",self.users+"/"+a["id"]).status_code,200)

    def test_group_auth_failure_and_recovery(self):
        self.assertEqual(self.client.get(self.groups).status_code,401)
        self.assertEqual(self.client.post(self.groups,headers={"Authorization":"Bearer wrong"},json={"displayName":"BAD"}).status_code,401)
        with patch.dict(os.environ,{"SCIM_BEARER_TOKEN":""}):
            self.assertEqual(self.req("GET",self.groups).status_code,503)
        self.assertEqual(self.req("GET",self.groups).json()["totalResults"],0)
        self.group()

    def test_user_jml_and_reconciliation(self):
        a=self.user("a")
        p=self.users+"/"+a["id"]
        lookup=self.req("GET",self.users,params={"filter":'userName eq "a@example.test"'}).json()
        self.assertEqual(lookup["totalResults"],1)
        self.assertEqual(lookup["Resources"][0]["externalId"],"okta-a")
        self.assertEqual(lookup["Resources"][0]["id"],a["id"])
        payload=dict(a,title="Engineer")
        payload[ENTERPRISE]={"department":"Engineering","employeeNumber":"EMP3001"}
        r=self.req("PUT",p,json=payload)
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(self.req("GET",p).json()[ENTERPRISE]["department"],"Engineering")
        for active in (False,True):
            r=self.patch(p,{"op":"replace","path":"active","value":active})
            self.assertEqual(r.status_code,200,r.text)
            stored=self.req("GET",p).json()
            self.assertIs(stored["active"],active)
            self.assertEqual(stored["id"],a["id"])
        self.assertEqual(self.req("GET",self.users).json()["totalResults"],1)

if __name__=="__main__":
    unittest.main()
