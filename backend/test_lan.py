import os
import unittest
from unittest.mock import patch
import test_server as baseline
import server

class LANPreviewTests(unittest.TestCase):
    setUp=baseline.WorkflowTests.setUp
    tearDown=baseline.WorkflowTests.tearDown
    request=baseline.WorkflowTests.request

    def test_qr_origin_is_the_configured_wifi_address(self):
        with patch.object(server,"ORIGIN","http://192.168.100.8:5173"):
            status,result=self.request("/api/config")
            self.assertEqual(status,200)
            self.assertEqual(result["shareOrigin"],"http://192.168.100.8:5173")

    def test_local_browser_and_phone_can_submit_but_other_origins_cannot(self):
        with patch.object(server,"ORIGIN","http://192.168.100.8:5173"),patch.dict(os.environ,{
            "DEV_ALLOWED_ORIGINS":"http://localhost:5173,http://127.0.0.1:5173"}):
            for origin in ("http://192.168.100.8:5173","http://localhost:5173","http://127.0.0.1:5173"):
                status,_=self.request("/api/auth/login",{"email":"unknown@example.com","password":"bad"},
                                      headers={"Origin":origin})
                self.assertEqual(status,401,origin)
            self.assertEqual(self.request("/api/auth/login",{},headers={"Origin":"http://192.168.100.9:5173"})[0],403)
            self.assertEqual(self.request("/api/auth/login",{},headers={"Origin":"https://evil.example"})[0],403)

    def test_development_origins_are_disabled_for_live_payments(self):
        with patch.object(server,"MODE","daraja-live"),patch.object(server,"ORIGIN","https://example.org"),patch.dict(
            os.environ,{"DEV_ALLOWED_ORIGINS":"http://localhost:5173"}):
            self.assertFalse(server.allowed_request_origin("http://localhost:5173"))
            self.assertTrue(server.allowed_request_origin("https://example.org"))

    def test_development_allowlist_rejects_wildcards_and_public_hosts(self):
        with patch.object(server,"ORIGIN","http://192.168.100.8:5173"),patch.dict(os.environ,{
            "DEV_ALLOWED_ORIGINS":"*,http://evil.example:5173,http://localhost:1234"}):
            for origin in ("*","http://evil.example:5173","http://localhost:1234"):
                self.assertFalse(server.allowed_request_origin(origin))
