import concurrent.futures
import http.cookiejar
import json
import os
import secrets
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, build_opener, HTTPCookieProcessor
from http.server import ThreadingHTTPServer
os.environ["PYTHON_DOTENV_DISABLED"]="1"
import server

class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        server.DB_PATH = Path(self.temp.name) / "app.sqlite3"
        server.MODE = "simulation"
        server.FEE_BPS = 0
        server.init_db()
        self.http = ThreadingHTTPServer(("127.0.0.1",0), server.Handler)
        self.thread = threading.Thread(target=self.http.serve_forever,daemon=True)
        self.thread.start()
        self.base = "http://127.0.0.1:" + str(self.http.server_port)
        self.client = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join()
        self.temp.cleanup()
    def request(self,path,body=None,method=None,headers=None,client=None):
        req = Request(self.base+path, data=json.dumps(body).encode() if body is not None else None,
                      method=method or ("POST" if body is not None else "GET"),
                      headers={"Content-Type":"application/json",**(headers or {})})
        try:
            with (client or self.client).open(req) as r:
                return r.status,json.load(r)
        except HTTPError as e:
            with e:
                return e.code,json.load(e)
    def signup(self,username="louis"):
        status,data=self.request("/api/auth/signup",{"username":username,"email":username+"@example.com",
            "password":"Password123!","displayName":"Louis Gitonga","phone":"0712345678","termsAccepted":True})
        self.assertEqual(status,201,data)
        return data["user"]
    def tip(self,amount=500,key=None,token=None,username="louis",**extra):
        token=token or secrets.token_urlsafe(32)
        payload={"amount":amount,"phone":"0711111111","requestKey":key or secrets.token_hex(16),
                 "supporterName":"Brian","message":"Keep creating",**extra}
        status,data=self.request("/api/creators/"+username+"/tips",payload,headers={"X-Checkout-Token":token})
        return status,data,token,payload
    def settle(self,data,token,outcome="paid"):
        return self.request("/api/tips/"+data["tip"]["id"]+"/simulate",{"outcome":outcome},
                            headers={"X-Checkout-Token":token})
    def balance(self):
        return self.request("/api/me")[1]["stats"]["balance"]
    def test_auth_and_public_privacy(self):
        self.assertEqual(self.request("/api/me")[0],401)
        self.signup()
        self.assertEqual(self.request("/api/me")[1]["user"]["phone"],"254712345678")
        public=self.request("/api/creators/louis")[1]
        self.assertNotIn("email",public["creator"])
        self.assertNotIn("phone",public["creator"])
        self.assertNotIn("balance",public["stats"])
        self.request("/api/auth/logout",{})
        self.assertEqual(self.request("/api/me")[0],401)
        self.assertEqual(self.request("/api/auth/login",{"email":"louis@example.com","password":"bad"})[0],401)
        self.assertEqual(self.request("/api/auth/login",{"email":"louis@example.com","password":"Password123!"})[0],200)
    def test_pending_failed_and_replayed_payments(self):
        self.signup()
        _,data,token,_=self.tip()
        self.assertEqual(self.balance(),0)
        self.assertEqual(self.settle(data,token)[0],200)
        self.assertEqual(self.balance(),500)
        self.settle(data,token)
        self.settle(data,token,"failed")
        self.assertEqual(self.balance(),500)
        _,failed,ftoken,_=self.tip(100)
        self.settle(failed,ftoken,"failed")
        self.assertEqual(self.balance(),500)
    def test_idempotency_and_private_checkout(self):
        self.signup()
        status,data,token,payload=self.tip()
        self.assertEqual(status,201)
        status,retry=self.request("/api/creators/louis/tips",payload,headers={"X-Checkout-Token":token})
        self.assertEqual(status,200)
        self.assertEqual(data["tip"]["id"],retry["tip"]["id"])
        self.assertEqual(self.request("/api/creators/louis/tips",payload,headers={"X-Checkout-Token":"x"*40})[0],409)
        payload["amount"]=600
        self.assertEqual(self.request("/api/creators/louis/tips",payload,headers={"X-Checkout-Token":token})[0],409)
        self.assertEqual(self.request("/api/tips/"+data["tip"]["id"])[0],404)
    def test_invalid_amount_and_phone(self):
        self.signup()
        for amount in (0,-1,1.5,True,150001,"500"):
            self.assertEqual(self.tip(amount)[0],400)
        self.assertEqual(self.tip(phone="12345")[0],400)
        self.assertEqual(self.request("/api/auth/signup",[])[0],400)
    def test_anonymous_support_and_fee_snapshot(self):
        self.signup()
        server.FEE_BPS=500
        _,data,token,_=self.tip(1000,anonymous=True)
        server.FEE_BPS=1000
        self.settle(data,token)
        self.assertEqual(self.balance(),950)
        public=self.request("/api/creators/louis")[1]["tips"][0]
        self.assertEqual(public["supporterName"],"Anonymous")
        self.assertNotIn("phone",public)
        self.assertNotIn("mpesaCode",public)
    def test_withdrawal_reserves_once_and_failure_releases(self):
        self.signup()
        _,data,token,_=self.tip(1000)
        self.settle(data,token)
        body={"amount":600,"password":"Password123!","requestKey":secrets.token_hex(16)}
        status,result=self.request("/api/withdrawals",body)
        self.assertEqual(status,201,result)
        self.assertEqual(self.balance(),400)
        self.assertEqual(self.request("/api/withdrawals",body)[0],200)
        self.assertEqual(self.balance(),400)
        self.request("/api/withdrawals/"+result["withdrawal"]["id"]+"/simulate",{"outcome":"failed"})
        self.assertEqual(self.balance(),1000)
    def test_concurrent_withdrawals_cannot_overdraw(self):
        self.signup()
        _,data,token,_=self.tip(1000)
        self.settle(data,token)
        with server.database() as db:
            user=db.execute("SELECT id FROM users").fetchone()[0]
            session=secrets.token_urlsafe(32)
            db.execute("INSERT INTO sessions VALUES(?,?,?)",(server.digest(session),user,9999999999))
        def attempt(_):
            return self.request("/api/withdrawals",{"amount":600,"password":"Password123!","requestKey":secrets.token_hex(16)},
                headers={"Cookie":"fk254_session="+session},client=build_opener())[0]
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            statuses=sorted(pool.map(attempt,range(2)))
        self.assertEqual(statuses,[201,409])
        self.assertEqual(self.balance(),400)
    def test_withdrawal_minimum_and_auth(self):
        self.signup()
        self.assertEqual(self.request("/api/withdrawals",{"amount":499,"password":"Password123!","requestKey":"a"*32})[0],400)
        self.assertEqual(self.request("/api/withdrawals",{"amount":500,"password":"bad","requestKey":"a"*32})[0],403)
        self.request("/api/auth/logout",{})
        self.assertEqual(self.request("/api/withdrawals",{"amount":500,"requestKey":"a"*32})[0],401)
    def test_profile_changes_and_password_rotation(self):
        self.signup()
        self.assertEqual(self.request("/api/me",{"phone":"0722222222"},method="PUT")[0],403)
        self.assertEqual(self.request("/api/me",{"displayName":"New name","bio":"Hello","website":"https://example.com"},method="PUT")[0],200)
        self.assertEqual(self.request("/api/creators/louis")[1]["creator"]["displayName"],"New name")
        self.assertEqual(self.request("/api/me",{"website":"javascript:alert(1)"},method="PUT")[0],400)
        self.assertEqual(self.request("/api/me",{"newPassword":"Updated123!","currentPassword":"Password123!"},method="PUT")[0],200)
        self.request("/api/auth/logout",{})
        self.assertEqual(self.request("/api/auth/login",{"email":"louis@example.com","password":"Updated123!"})[0],200)
    def test_password_recovery_single_use_and_revocation(self):
        self.signup()
        self.assertEqual(self.request("/api/auth/forgot-password",{"email":"louis@example.com"})[0],200)
        token=(server.DB_PATH.parent/"reset-outbox.txt").read_text().split("#")[1]
        self.assertEqual(self.request("/api/auth/reset-password",{"token":token,"password":"Reset123!"})[0],200)
        self.assertEqual(self.request("/api/me")[0],401)
        self.assertEqual(self.request("/api/auth/reset-password",{"token":token,"password":"Reset123!"})[0],400)
    def test_payment_modes_cannot_mix_balances(self):
        self.signup()
        self.tip()
        server.MODE = "daraja-live"
        with self.assertRaises(RuntimeError):
            server.init_db()

    def test_origin_and_disabled_mode(self):
        self.assertEqual(self.request("/api/auth/login",{},headers={"Origin":"https://evil.example"})[0],403)
        self.signup()
        server.MODE="disabled"
        self.assertEqual(self.tip()[0],503)
    def test_daraja_callback_verification_and_replay(self):
        self.signup()
        _,data,token,_=self.tip()
        with server.database() as db:
            db.execute("UPDATE tips SET checkout='checkout-1' WHERE id=?",(data["tip"]["id"],))
        server.MODE="daraja-sandbox"
        secret="x"*40
        callback={"Body":{"stkCallback":{"CheckoutRequestID":"checkout-1","ResultCode":0,
            "CallbackMetadata":{"Item":[{"Name":"Amount","Value":500},{"Name":"PhoneNumber","Value":254711111111},
                {"Name":"MpesaReceiptNumber","Value":"MPESA123"}]}}}}
        fields={"BusinessShortCode":"174379","Timestamp":"20260101000000","Password":"fake"}
        with patch.dict(os.environ,{"MPESA_CALLBACK_SECRET":secret}),patch.object(server,"stk_fields",return_value=fields),patch.object(server,"daraja",return_value={"ResultCode":0}):
            self.assertEqual(self.request("/api/mpesa/callback/wrong",callback)[0],404)
            callback["Body"]["stkCallback"]["CallbackMetadata"]["Item"][0]["Value"]=100
            self.assertEqual(self.request("/api/mpesa/callback/"+secret,callback)[0],409)
            self.assertEqual(self.balance(),0)
            callback["Body"]["stkCallback"]["CallbackMetadata"]["Item"][0]["Value"]=500
            self.assertEqual(self.request("/api/mpesa/callback/"+secret,callback)[0],200)
            self.assertEqual(self.request("/api/mpesa/callback/"+secret,callback)[0],200)
            self.assertEqual(self.balance(),500)
        self.assertEqual(self.settle(data,token)[0],403)

if __name__=="__main__":
    unittest.main()
