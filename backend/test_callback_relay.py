import importlib.util
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request,urlopen

spec=importlib.util.spec_from_file_location("callback_relay",Path(__file__).resolve().parents[1]/"scripts/sandbox_callbacks.py")
relay=importlib.util.module_from_spec(spec);spec.loader.exec_module(relay)

class CallbackRelayTests(unittest.TestCase):
    def setUp(self):
        self.received=[]
        received=self.received
        class Upstream(BaseHTTPRequestHandler):
            def log_message(self,*_):pass
            def do_POST(self):
                payload=self.rfile.read(int(self.headers["Content-Length"]))
                received.append((self.path,self.headers,payload))
                self.send_response(200);self.send_header("Content-Type","application/json");self.end_headers()
                self.wfile.write(b'{"ResultCode":0}')
        self.upstream=ThreadingHTTPServer(("127.0.0.1",0),Upstream)
        self.secret="test-callback-"+"a"*40
        self.http=ThreadingHTTPServer(("127.0.0.1",0),relay.make_handler(self.secret,self.upstream.server_port))
        self.threads=[threading.Thread(target=server.serve_forever,daemon=True) for server in (self.upstream,self.http)]
        for thread in self.threads:thread.start()
        self.base=f"http://127.0.0.1:{self.http.server_port}"
    def tearDown(self):
        for server in (self.http,self.upstream):server.shutdown();server.server_close()
        for thread in self.threads:thread.join()
    def test_app_and_setup_routes_are_never_forwarded(self):
        for path in ("/","/signup","/api/auth/signup","/credentials","/api/mpesa/callback/wrong"):
            request=Request(self.base+path,data=b"{}",headers={"Content-Type":"application/json"})
            with self.assertRaises(HTTPError) as error:urlopen(request)
            self.assertEqual(error.exception.code,404);error.exception.close()
        self.assertEqual(self.received,[])
    def test_only_exact_callback_is_forwarded_without_browser_credentials(self):
        request=Request(self.base+"/api/mpesa/callback/"+self.secret,data=b'{"Body":{"stkCallback":{}}}',
            headers={"Content-Type":"application/json","Cookie":"private-session-value","Origin":"https://external.example"})
        with urlopen(request) as response:self.assertEqual(json.load(response)["ResultCode"],0)
        self.assertEqual(len(self.received),1)
        path,headers,payload=self.received[0]
        self.assertEqual(path,"/api/mpesa/callback/"+self.secret)
        self.assertIsNone(headers.get("Cookie"))
        self.assertIsNone(headers.get("Origin"))
