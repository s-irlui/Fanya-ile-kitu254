import importlib.util
import io
import json
import os
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request,urlopen
from dotenv import dotenv_values

SCRIPT=Path(__file__).resolve().parents[1]/"scripts/setup_mpesa.py"
spec=importlib.util.spec_from_file_location("private_setup",SCRIPT)
setup=importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)

class PrivateSetupTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/".env"
        self.path.write_text("PAYMENT_MODE=disabled\nSMTP_HOST=keep.example.com\n")
        self.values={"MPESA_CONSUMER_KEY":"test-key-"+"a"*32,"MPESA_CONSUMER_SECRET":"test-secret-"+"b"*32,"MPESA_PASSKEY":"test-pass-"+"c"*64}
    def tearDown(self):
        self.temp.cleanup()
    def test_save_keeps_settings_private_and_does_not_activate_payments(self):
        response=setup.save_credentials(self.path,self.values)
        saved=dotenv_values(self.path)
        self.assertEqual(saved["PAYMENT_MODE"],"disabled")
        self.assertEqual(saved["SMTP_HOST"],"keep.example.com")
        self.assertEqual(saved["MPESA_SHORTCODE"],"174379")
        self.assertGreaterEqual(len(saved["MPESA_CALLBACK_SECRET"]),32)
        self.assertEqual(self.path.stat().st_mode&0o777,0o600)
        for secret in self.values.values():
            self.assertNotIn(secret,json.dumps(response))
        self.assertEqual(saved["MPESA_CONSUMER_KEY"],self.values["MPESA_CONSUMER_KEY"])
    def test_invalid_values_do_not_partially_write(self):
        original=self.path.read_text()
        values={**self.values,"MPESA_PASSKEY":"*****"}
        with self.assertRaises(ValueError):
            setup.save_credentials(self.path,values)
        self.assertEqual(self.path.read_text(),original)
    def test_live_configuration_cannot_be_overwritten(self):
        self.path.write_text("PAYMENT_MODE=daraja-live\n")
        with self.assertRaises(ValueError):
            setup.save_credentials(self.path,self.values)
        self.assertEqual(self.path.read_text(),"PAYMENT_MODE=daraja-live\n")
    def test_existing_secret_values_are_kept_when_fields_are_blank(self):
        setup.save_credentials(self.path,self.values)
        setup.save_credentials(self.path,{})
        self.assertEqual(dotenv_values(self.path)["MPESA_PASSKEY"],self.values["MPESA_PASSKEY"])
    def test_http_rejects_cross_site_and_missing_session_token(self):
        token="test-setup-token"
        http=ThreadingHTTPServer(("127.0.0.1",0),BaseHTTPRequestHandler)
        port=http.server_port
        http.RequestHandlerClass=setup.make_handler(self.path,token,"test-nonce",port)
        thread=threading.Thread(target=http.serve_forever,daemon=True);thread.start()
        try:
            for origin,provided in (("https://evil.example",token),(f"http://localhost:{port}","wrong")):
                request=Request(f"http://127.0.0.1:{port}/credentials",data=json.dumps(self.values).encode(),
                    headers={"Content-Type":"application/json","Origin":origin,"X-Setup-Token":provided})
                with self.assertRaises(HTTPError) as error:
                    urlopen(request)
                self.assertEqual(error.exception.code,403);error.exception.close()
            self.assertNotIn("MPESA_CONSUMER_KEY",self.path.read_text())
            request=Request(f"http://127.0.0.1:{port}/credentials",data=json.dumps(self.values).encode(),
                headers={"Content-Type":"application/json","Origin":f"http://localhost:{port}","X-Setup-Token":token})
            output=io.StringIO()
            with redirect_stdout(output),urlopen(request) as response:
                result=response.read().decode()
            for secret in self.values.values():
                self.assertNotIn(secret,result)
                self.assertNotIn(secret,output.getvalue())
        finally:
            http.shutdown();http.server_close();thread.join()
