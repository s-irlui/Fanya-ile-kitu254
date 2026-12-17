import base64
import io
import json
import os
import secrets
import time
import unittest
from unittest.mock import patch
import features
os.environ["PYTHON_DOTENV_DISABLED"]="1"
import server
import worker
import wsgi
import test_server as baseline

class FeatureTests(unittest.TestCase):
    setUp=baseline.WorkflowTests.setUp
    tearDown=baseline.WorkflowTests.tearDown
    request=baseline.WorkflowTests.request
    signup=baseline.WorkflowTests.signup
    tip=baseline.WorkflowTests.tip
    settle=baseline.WorkflowTests.settle
    balance=baseline.WorkflowTests.balance

    def verification_token(self,kind):
        status,result=self.request("/api/me/verification/request",{"kind":kind,"password":"Password123!"})
        self.assertEqual(status,200,result)
        worker.send_notifications()
        files=list((server.DB_PATH.parent/"outbox").glob("verify-*.json"))
        payload=next(json.loads(file.read_text()) for file in reversed(sorted(files,key=lambda p:p.stat().st_mtime)) if json.loads(file.read_text())["channel"]==("email" if kind=="email" else "sms"))
        return payload["body"].split("#")[1] if kind=="email" else payload["body"].split(": ")[1].split(".")[0]

    def verify(self,kind):
        return self.request("/api/me/verification/confirm",{"kind":kind,"token":self.verification_token(kind)})

    def test_verification_single_use_and_destination_change(self):
        self.signup()
        token=self.verification_token("phone")
        self.assertEqual(self.request("/api/me/verification/confirm",{"kind":"phone","token":token})[0],200)
        self.assertEqual(self.request("/api/me/verification/confirm",{"kind":"phone","token":token})[0],400)
        self.assertTrue(self.request("/api/me/verification")[1]["phoneVerified"])
        self.assertEqual(self.request("/api/me",{"phone":"0722222222","currentPassword":"Password123!"},method="PUT")[0],200)
        self.assertFalse(self.request("/api/me/verification")[1]["phoneVerified"])
        self.request("/api/me",{"phone":"0712345678","currentPassword":"Password123!"},method="PUT")
        self.assertFalse(self.request("/api/me/verification")[1]["phoneVerified"])
        self.assertEqual(self.verify("email")[0],200)

    def test_verification_attempt_limit_and_expiration(self):
        self.signup()
        token=self.verification_token("phone")
        for _ in range(5):
            self.assertEqual(self.request("/api/me/verification/confirm",{"kind":"phone","token":"wrong"})[0],400)
        self.assertEqual(self.request("/api/me/verification/confirm",{"kind":"phone","token":token})[0],400)
        with server.database() as db:
            db.execute("UPDATE verification SET expires=?",(time.time()-1,))
        self.assertEqual(self.request("/api/me/verification/confirm",{"kind":"phone","token":token})[0],400)

    def test_support_privacy_and_closure_hides_page(self):
        self.signup()
        status,case=self.request("/api/me/support",{"category":"payment","reference":"checkout-123","message":"My payment needs investigation."})
        self.assertEqual(status,201)
        self.assertEqual(self.request("/api/me/support")[1]["cases"][0]["id"],case["id"])
        self.assertEqual(self.request("/api/me/close",{"password":"bad","confirmation":"CLOSE"})[0],403)
        self.assertEqual(self.request("/api/me/close",{"password":"Password123!","confirmation":"CLOSE"})[0],200)
        self.assertEqual(self.request("/api/creators/louis")[0],404)
        self.assertEqual(self.request("/api/creators")[1]["creators"],[])
        self.request("/api/auth/logout",{})
        self.signup("other_creator")
        self.assertEqual(self.request("/api/me/support")[1]["cases"],[])

    def test_insights_dedupe_and_private_totals(self):
        self.signup()
        for _ in range(2):
            self.assertEqual(self.request("/api/creators/louis/view",{})[0],200)
        _,data,token,_=self.tip(1000)
        self.settle(data,token)
        self.tip(250)
        metrics=self.request("/api/me/insights")[1]["insights"]
        self.assertEqual(metrics["views"],1)
        self.assertEqual(metrics["checkoutConversion"],50)
        self.assertEqual(metrics["pending"],250)
        public=self.request("/api/creators/louis")[1]
        self.assertNotIn("insights",public)
        self.assertNotIn("emailVerified",public["creator"])

    def test_outbox_dedupe_retry_and_preference(self):
        user=self.signup()
        _,data,token,_=self.tip()
        self.settle(data,token)
        self.settle(data,token)
        with server.database() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM outbox WHERE id=?",("tip:"+data["tip"]["id"],)).fetchone()[0],1)
        with patch.object(worker,"deliver",side_effect=RuntimeError("temporary")):
            self.assertEqual(worker.send_notifications(),0)
        with server.database() as db:
            row=db.execute("SELECT * FROM outbox WHERE id=?",("tip:"+data["tip"]["id"],)).fetchone()
            self.assertEqual(row["status"],"queued")
            self.assertEqual(row["attempts"],1)
            db.execute("UPDATE outbox SET next_at=0")
        self.assertEqual(worker.send_notifications(),1)
        self.assertEqual(worker.send_notifications(),0)
        with server.database() as db:
            self.assertEqual(db.execute("SELECT body FROM outbox WHERE id=?",("tip:"+data["tip"]["id"],)).fetchone()[0],"")

    def prepared_withdrawal(self):
        user=self.signup()
        _,tip,token,_=self.tip(1000)
        self.settle(tip,token)
        status,result=self.request("/api/withdrawals",{"amount":500,"password":"Password123!","requestKey":secrets.token_hex(16)})
        self.assertEqual(status,201)
        with server.database() as db:
            db.execute("UPDATE account_state SET email_verified=?,phone_verified=? WHERE user_id=?",(user["email"],user["phone"],user["id"]))
        return result["withdrawal"]

    def payout_environment(self):
        return patch.dict(os.environ,{"AUTO_PAYOUTS":"1","MPESA_B2C_INITIATOR":"test",
            "MPESA_B2C_SECURITY_CREDENTIAL":"test-credential","MPESA_B2C_SHORTCODE":"600000",
            "MPESA_PAYOUT_CALLBACK_URL":"https://example.com/api/mpesa/payout"})

    def test_payout_timeout_never_resubmits_or_releases_balance(self):
        row=self.prepared_withdrawal()
        server.MODE="daraja-sandbox"
        with self.payout_environment(),patch.object(server,"daraja",side_effect=server.Problem(502,"uncertain")) as provider:
            self.assertEqual(worker.payouts(),0)
            self.assertEqual(worker.payouts(),0)
            self.assertEqual(provider.call_count,1)
        self.assertEqual(self.balance(),500)
        with server.database() as db:
            self.assertEqual(db.execute("SELECT state FROM provider_jobs WHERE withdrawal_id=?",(row["id"],)).fetchone()[0],"review")

    def test_payout_callback_checks_amount_and_replay(self):
        row=self.prepared_withdrawal()
        server.MODE="daraja-sandbox"
        with self.payout_environment(),patch.object(server,"daraja",return_value={"ResponseCode":"0","ConversationID":"conversation","OriginatorConversationID":"originator"}) as provider:
            self.assertEqual(worker.payouts(),1)
            payload=provider.call_args.args[1]
        path="/api/mpesa/payout/result/"+payload["ResultURL"].rsplit("/",1)[1]
        result={"Result":{"ResultCode":0,"ConversationID":"conversation","OriginatorConversationID":"originator",
            "TransactionID":"REALPAYOUT123","ResultParameters":{"ResultParameter":[
                {"Key":"TransactionAmount","Value":400},
                {"Key":"ReceiverPartyPublicName","Value":"254712345678 - Test Creator"}]}}}
        self.assertEqual(self.request(path,result)[0],409)
        result["Result"]["ResultParameters"]["ResultParameter"][0]["Value"]=500
        self.assertEqual(self.request(path,result)[0],200)
        self.assertEqual(self.request(path,result)[0],200)
        self.assertEqual(self.balance(),500)
        self.assertEqual(self.request("/api/me")[1]["withdrawals"][0]["receipt"],"REALPAYOUT123")

    def test_reconciliation_never_invents_receipt(self):
        self.signup()
        _,data,_,_=self.tip()
        with server.database() as db:
            db.execute("UPDATE tips SET checkout='checkout' WHERE id=?",(data["tip"]["id"],))
        server.MODE="daraja-sandbox"
        with patch.object(server,"stk_fields",return_value={}),patch.object(server,"daraja",return_value={"ResultCode":"0"}) as provider:
            self.assertEqual(worker.reconcile(),1)
            self.assertEqual(worker.reconcile(),0)
            self.assertEqual(provider.call_count,1)
        self.assertEqual(self.balance(),0)
        with server.database() as db:
            row=db.execute("SELECT * FROM tips WHERE id=?",(data["tip"]["id"],)).fetchone()
            self.assertEqual(row["status"],"review")
            self.assertIsNone(row["receipt"])

    def test_live_withdrawal_requires_both_verified_destinations(self):
        self.signup()
        server.MODE="daraja-sandbox"
        self.assertEqual(self.request("/api/withdrawals",{"amount":500,"password":"Password123!","requestKey":secrets.token_hex(16)})[0],403)

    def test_refund_reservation_removes_available_funds_once(self):
        self.signup()
        _,tip,token,_=self.tip(1000)
        self.settle(tip,token)
        with server.database() as db:
            db.execute("INSERT INTO refunds VALUES(?,'requested',NULL,'Test refund',?)",(tip["tip"]["id"],server.stamp()))
        self.assertEqual(self.balance(),0)
        with server.database() as db:
            db.execute("UPDATE refunds SET status='paid',receipt='REFUND123' WHERE tip_id=?",(tip["tip"]["id"],))
        self.assertEqual(self.balance(),0)

    def test_avatar_reencoding_and_invalid_file_rejection(self):
        from PIL import Image
        self.signup()
        self.assertEqual(self.request("/api/me/avatar",{"data":base64.b64encode(b"<svg>bad</svg>").decode()})[0],400)
        output=io.BytesIO()
        Image.new("RGB",(32,48),(0,160,80)).save(output,format="PNG")
        status,result=self.request("/api/me/avatar",{"data":base64.b64encode(output.getvalue()).decode()})
        self.assertEqual(status,201,result)
        with server.database() as db:
            row=db.execute("SELECT data FROM assets").fetchone()
            self.assertEqual(row["data"][:2],b"\xff\xd8")
        self.assertEqual(self.request("/api/me",{"avatar":result["avatar"]},method="PUT")[0],200)
        self.assertEqual(self.request("/api/me",{"avatar":"/api/assets/"+"a"*32},method="PUT")[0],400)

    def test_wsgi_origin_cookie_and_security_headers(self):
        application=wsgi.create_app()
        response=[]
        def start(status,headers):
            response.append((status,dict(headers)))
        body=json.dumps({"email":"unknown@example.com","password":"bad"}).encode()
        result=application({"REQUEST_METHOD":"POST","PATH_INFO":"/api/auth/login",
            "CONTENT_TYPE":"application/json","CONTENT_LENGTH":str(len(body)),
            "HTTP_ORIGIN":"https://evil.example","wsgi.input":io.BytesIO(body)},start)
        self.assertTrue(response[0][0].startswith("403"))
        self.assertIn("Content-Security-Policy",response[0][1])
        self.assertIn(b"origin",b"".join(result))


    def test_backup_restores_consistent_ledger(self):
        import backup
        import sqlite3
        from contextlib import closing
        self.signup()
        _,tip,token,_=self.tip(1000)
        self.settle(tip,token)
        target=backup.snapshot(server.DB_PATH.parent/"backups"/"test.sqlite3")
        with closing(sqlite3.connect(target)) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0],"ok")
            self.assertEqual(db.execute("SELECT SUM(amount-fee) FROM tips WHERE status='paid'").fetchone()[0],1000)
        with patch.dict(os.environ,{"BACKUP_DIRECTORY":str(server.DB_PATH.parent/"scheduled")}):
            self.assertIsNotNone(backup.scheduled())
            self.assertIsNone(backup.scheduled())

    def test_closure_reserves_subminimum_balance_once(self):
        self.signup()
        _,tip,token,_=self.tip(100)
        self.settle(tip,token)
        self.assertEqual(self.request("/api/me/close",{"password":"Password123!","confirmation":"CLOSE"})[0],200)
        status,result=self.request("/api/me/closure-payout",{"password":"Password123!"})
        self.assertEqual(status,201,result)
        self.assertEqual(result["payout"]["amount"],100)
        self.assertEqual(self.balance(),0)
        self.assertEqual(self.request("/api/me/closure-payout",{"password":"Password123!"})[0],200)
        self.assertEqual(self.balance(),0)

    def test_restricted_account_cannot_bypass_review_with_closure(self):
        user=self.signup()
        with server.database() as db:
            db.execute("UPDATE account_state SET state='restricted' WHERE user_id=?",(user["id"],))
        self.assertEqual(self.request("/api/me/close",{"password":"Password123!","confirmation":"CLOSE"})[0],403)
        self.assertEqual(self.request("/api/withdrawals",{"amount":500,"password":"Password123!","requestKey":secrets.token_hex(16)})[0],403)
        self.assertEqual(self.request("/api/me/support",{"category":"account","message":"Please review the account restriction."})[0],201)


    def test_early_callback_is_recovered_once(self):
        self.signup()
        _,tip,_,_=self.tip(500)
        server.MODE="daraja-sandbox"
        secret="c"*40
        callback={"Body":{"stkCallback":{"CheckoutRequestID":"early-checkout","ResultCode":0,
            "CallbackMetadata":{"Item":[{"Name":"Amount","Value":500},{"Name":"PhoneNumber","Value":254711111111},
                {"Name":"MpesaReceiptNumber","Value":"EARLYRECEIPT123"}]}}}}
        with patch.dict(os.environ,{"MPESA_CALLBACK_SECRET":secret}),patch.object(server,"stk_fields",return_value={}),patch.object(server,"daraja",return_value={"ResultCode":0}):
            self.assertEqual(self.request("/api/mpesa/callback/"+secret,callback)[0],200)
            self.assertEqual(self.balance(),0)
            with server.database() as db:
                db.execute("UPDATE tips SET checkout='early-checkout' WHERE id=?",(tip["tip"]["id"],))
            self.assertEqual(worker.replay_callbacks(),1)
            self.assertEqual(worker.replay_callbacks(),0)
            self.assertEqual(self.balance(),500)

    def test_slow_stk_does_not_lock_health_requests(self):
        import concurrent.futures
        import threading
        self.signup()
        server.MODE="daraja-sandbox"
        entered=threading.Event()
        release=threading.Event()
        def provider(path,payload):
            entered.set()
            release.wait(5)
            return {"ResponseCode":"0","CheckoutRequestID":"slow-checkout"}
        with patch.dict(os.environ,{"MPESA_CALLBACK_URL":"https://example.com/api/mpesa/callback","MPESA_CALLBACK_SECRET":"s"*40}),patch.object(server,"stk_fields",return_value={"BusinessShortCode":"174379"}),patch.object(server,"daraja",side_effect=provider):
            with concurrent.futures.ThreadPoolExecutor(1) as pool:
                payment=pool.submit(self.tip)
                try:
                    self.assertTrue(entered.wait(3))
                    began=time.monotonic()
                    self.assertEqual(self.request("/api/health")[0],200)
                    self.assertLess(time.monotonic()-began,1.5)
                finally:
                    release.set()
                self.assertEqual(payment.result()[0],201)


    def test_password_reset_email_is_queued_without_blocking_api(self):
        self.signup()
        with patch.dict(os.environ,{"SMTP_HOST":"smtp.example.com","SMTP_FROM":"support@example.com"}):
            status,result=self.request("/api/auth/forgot-password",{"email":"louis@example.com"})
        self.assertEqual(status,200,result)
        with server.database() as db:
            row=db.execute("SELECT * FROM outbox WHERE id LIKE 'reset:%'").fetchone()
            self.assertIsNotNone(row)
            self.assertEqual(row["status"],"queued")
            self.assertIn("/reset-password#",row["body"])

    def test_operator_completes_closure_after_verified_final_payout(self):
        import contextlib
        import operations
        import sys
        self.signup()
        _,tip,token,_=self.tip(100)
        self.settle(tip,token)
        self.request("/api/me/close",{"password":"Password123!","confirmation":"CLOSE"})
        _,result=self.request("/api/me/closure-payout",{"password":"Password123!"})
        output=io.StringIO()
        with contextlib.redirect_stdout(output):
            with patch.object(sys,"argv",["operations.py","close-account","louis","--reason","Owner request"]):
                with self.assertRaises(server.Problem):
                    operations.main()
            with patch.object(sys,"argv",["operations.py","settle-closure-payout",result["payout"]["id"],"--status","paid","--receipt","VERIFIEDCLOSURE123"]):
                operations.main()
            with patch.object(sys,"argv",["operations.py","close-account","louis","--reason","Owner request"]):
                operations.main()
        self.assertEqual(self.request("/api/me")[0],401)
        self.assertEqual(self.request("/api/creators/louis")[0],404)
        with server.database() as db:
            self.assertEqual(db.execute("SELECT state FROM account_state").fetchone()[0],"closed")

if __name__=="__main__":
    unittest.main()
