import json
import os
import unittest
from unittest.mock import patch
import test_features as fixtures
import server
import worker

class CallbackRecoveryTests(unittest.TestCase):
    setUp = fixtures.FeatureTests.setUp
    tearDown = fixtures.FeatureTests.tearDown
    request = fixtures.FeatureTests.request
    signup = fixtures.FeatureTests.signup
    tip = fixtures.FeatureTests.tip
    settle = fixtures.FeatureTests.settle
    balance = fixtures.FeatureTests.balance
    prepared_withdrawal = fixtures.FeatureTests.prepared_withdrawal
    payout_environment = fixtures.FeatureTests.payout_environment

    def test_known_stk_callback_survives_upstream_query_outage(self):
        self.signup()
        _, tip, _, _ = self.tip(500)
        with server.database() as db:
            db.execute("UPDATE tips SET checkout='recoverable-checkout' WHERE id=?", (tip["tip"]["id"],))
        server.MODE = "daraja-sandbox"
        payload = {"Body":{"stkCallback":{"CheckoutRequestID":"recoverable-checkout","ResultCode":0,
            "CallbackMetadata":{"Item":[{"Name":"Amount","Value":500},
                {"Name":"PhoneNumber","Value":254711111111},{"Name":"MpesaReceiptNumber","Value":"RECOVERED123"}]}}}}
        secret = "r"*40
        with patch.dict(os.environ,{"MPESA_CALLBACK_SECRET":secret}),patch.object(server,"stk_fields",return_value={}):
            with patch.object(server,"daraja",side_effect=server.Problem(503,"Temporary verification outage")):
                self.assertEqual(self.request("/api/mpesa/callback/"+secret,payload)[0],503)
            self.assertEqual(self.balance(),0)
            with server.database() as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM callback_inbox").fetchone()[0],1)
            with patch.object(server,"daraja",return_value={"ResultCode":"0"}):
                self.assertEqual(worker.replay_callbacks(),1)
                self.assertEqual(worker.replay_callbacks(),0)
                self.assertEqual(self.request("/api/mpesa/callback/"+secret,payload)[0],200)
        self.assertEqual(self.balance(),500)
        with server.database() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM callback_inbox").fetchone()[0],0)

    def test_b2c_callback_before_submission_response_is_replayed_once(self):
        withdrawal = self.prepared_withdrawal()
        server.MODE = "daraja-sandbox"
        def provider(_path, request):
            payload = {"Result":{"ResultCode":0,"ConversationID":"early-conversation",
                "OriginatorConversationID":"early-originator","TransactionID":"EARLYB2C123",
                "ResultParameters":{"ResultParameter":[{"Key":"TransactionAmount","Value":500},
                    {"Key":"ReceiverPartyPublicName","Value":"254712345678 - Test Creator"}]}}}
            token = request["ResultURL"].rsplit("/",1)[1]
            response = self.request("/api/mpesa/payout/result/"+token,payload)
            self.assertEqual(response[0],200,response)
            return {"ResponseCode":"0","ConversationID":"early-conversation","OriginatorConversationID":"early-originator"}
        with self.payout_environment(),patch.object(server,"daraja",side_effect=provider):
            self.assertEqual(worker.payouts(),1)
        with server.database() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM payout_callback_inbox").fetchone()[0],1)
            self.assertEqual(db.execute("SELECT status FROM withdrawals WHERE id=?",(withdrawal["id"],)).fetchone()[0],"requested")
        self.assertEqual(worker.replay_payout_callbacks(),1)
        self.assertEqual(worker.replay_payout_callbacks(),0)
        self.assertEqual(self.balance(),500)
        with server.database() as db:
            self.assertEqual(db.execute("SELECT status,receipt FROM withdrawals WHERE id=?",(withdrawal["id"],)).fetchone()[:],
                             ("paid","EARLYB2C123"))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM payout_callback_inbox").fetchone()[0],0)

    def test_mismatched_payout_correlation_never_releases_funds(self):
        withdrawal = self.prepared_withdrawal()
        server.MODE = "daraja-sandbox"
        with self.payout_environment(),patch.object(server,"daraja",return_value={
            "ResponseCode":"0","ConversationID":"correct","OriginatorConversationID":"correct-originator"}) as provider:
            self.assertEqual(worker.payouts(),1)
            token=provider.call_args.args[1]["ResultURL"].rsplit("/",1)[1]
        payload={"Result":{"ResultCode":0,"ConversationID":"wrong","OriginatorConversationID":"wrong"}}
        self.assertEqual(self.request("/api/mpesa/payout/result/"+token,payload)[0],503)
        self.assertEqual(worker.replay_payout_callbacks(),0)
        self.assertEqual(self.balance(),500)
        with server.database() as db:
            self.assertEqual(db.execute("SELECT status FROM withdrawals WHERE id=?",(withdrawal["id"],)).fetchone()[0],"requested")
