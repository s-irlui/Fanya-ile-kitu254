import json
import unittest
from unittest.mock import patch
import test_server as baseline
import server
import admin

class AdminRoleTests(unittest.TestCase):
    setUp=baseline.WorkflowTests.setUp
    tearDown=baseline.WorkflowTests.tearDown
    request=baseline.WorkflowTests.request
    signup=baseline.WorkflowTests.signup
    tip=baseline.WorkflowTests.tip
    settle=baseline.WorkflowTests.settle

    def promote(self, username="owner"):
        with server.database() as db:
            user=db.execute("SELECT * FROM users WHERE username=?",(username,)).fetchone()
            admin.set_role(server,db,user,"admin")

    def login(self, username="owner"):
        status,result=self.request("/api/auth/login",{"email":username+"@example.com","password":"Password123!"})
        self.assertEqual(status,200,result)
        return result

    def test_signup_and_profile_cannot_grant_admin(self):
        status,result=self.request("/api/auth/signup",{"username":"creator","email":"creator@example.com",
            "password":"Password123!","displayName":"Test Creator","phone":"0712345678",
            "termsAccepted":True,"role":"admin","isAdmin":True})
        self.assertEqual(status,201,result)
        self.assertEqual(result["user"]["role"],"creator")
        status,result=self.request("/api/me",{"role":"admin","isAdmin":True},method="PUT")
        self.assertEqual(status,200)
        self.assertEqual(result["user"]["role"],"creator")
        self.assertEqual(self.request("/api/admin/overview")[0],403)
        self.assertNotIn("role",self.request("/api/creators/creator")[1]["creator"])

    def test_admin_api_requires_role_and_excludes_credentials(self):
        self.assertEqual(self.request("/api/admin/overview")[0],401)
        self.signup("owner")
        self.assertEqual(self.request("/api/admin/overview")[0],403)
        self.promote()
        self.assertEqual(self.request("/api/me")[0],401)
        self.assertEqual(self.login()["user"]["role"],"admin")
        status,result=self.request("/api/admin/overview")
        self.assertEqual(status,200,result)
        self.assertEqual(result["users"][0]["role"],"admin")
        serialized=json.dumps(result)
        for field in ('passwordHash','"password"','callback_token','"token"','MPESA_CONSUMER_SECRET'):
            self.assertNotIn(field,serialized)

    def test_role_revocation_invalidates_sessions_and_backend_access(self):
        self.signup("owner")
        self.promote()
        self.login()
        with server.database() as db:
            user=db.execute("SELECT * FROM users WHERE username='owner'").fetchone()
            admin.set_role(server,db,user,"creator")
        self.assertEqual(self.request("/api/admin/overview")[0],401)
        self.assertEqual(self.login()["user"]["role"],"creator")
        self.assertEqual(self.request("/api/admin/overview")[0],403)

    def test_admin_can_restrict_clients_but_not_admin_accounts(self):
        owner=self.signup("owner")
        self.promote()
        self.request("/api/auth/logout",{})
        client=self.signup("client")
        self.login()
        endpoint="/api/admin/users/"+client["id"]+"/state"
        body={"state":"restricted","reason":"Review a reported profile","password":"bad"}
        self.assertEqual(self.request(endpoint,body)[0],403)
        body["password"]="Password123!"
        self.assertEqual(self.request(endpoint,body)[0],200)
        self.assertEqual(self.request("/api/creators/client")[0],404)
        body["state"]="active"
        self.assertEqual(self.request(endpoint,body)[0],200)
        self.assertEqual(self.request("/api/creators/client")[0],200)
        self.assertEqual(self.request("/api/admin/users/"+owner["id"]+"/state",body)[0],403)

    def test_support_reply_is_admin_only_and_visible_to_client(self):
        self.signup("owner")
        self.promote()
        self.request("/api/auth/logout",{})
        self.signup("client")
        status,case=self.request("/api/me/support",{"category":"account","message":"Please help with my creator page."})
        self.assertEqual(status,201,case)
        endpoint="/api/admin/support/"+case["id"]+"/reply"
        body={"message":"We have reviewed your request.","password":"Password123!","close":True}
        self.assertEqual(self.request(endpoint,body)[0],403)
        self.login()
        self.assertEqual(self.request(endpoint,body)[0],200)
        self.login("client")
        item=self.request("/api/me/support")[1]["cases"][0]
        self.assertEqual(item["reply"],body["message"])
        self.assertEqual(item["status"],"closed")

    def test_restricted_admin_cannot_use_platform_api(self):
        owner=self.signup("owner")
        self.promote()
        self.login()
        with server.database() as db:
            db.execute("UPDATE account_state SET state='restricted' WHERE user_id=?",(owner["id"],))
        self.assertEqual(self.request("/api/admin/overview")[0],403)
