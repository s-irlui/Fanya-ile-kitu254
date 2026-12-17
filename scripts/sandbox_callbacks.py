"""Temporary callback-only HTTPS tunnel for Daraja sandbox. Never exposes the app UI."""
import argparse
import hmac
import json
import os
import re
import signal
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError,URLError
from urllib.request import Request,urlopen
from dotenv import dotenv_values,set_key

ROOT=Path(__file__).resolve().parents[1]
ENV_FILE=ROOT/".env"

def make_handler(secret,target_port):
    expected="/api/mpesa/callback/"+secret
    class Relay(BaseHTTPRequestHandler):
        def log_message(self,*_):
            pass
        def respond(self,status,payload):
            self.send_response(status)
            self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(payload)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.end_headers();self.wfile.write(payload)
        def do_GET(self):
            self.respond(404,b'{"error":"Not found."}')
        def do_POST(self):
            if not hmac.compare_digest(self.path,expected):
                return self.respond(404,b'{"error":"Not found."}')
            if self.headers.get("Content-Type","").split(";")[0]!="application/json":
                return self.respond(415,b'{"error":"Expected JSON."}')
            try:
                size=int(self.headers.get("Content-Length","0"))
                if not 0<size<=100000:
                    return self.respond(413,b'{"error":"Invalid request size."}')
                self.connection.settimeout(5)
                payload=self.rfile.read(size)
                body=json.loads(payload)
                if not isinstance(body,dict):
                    raise ValueError()
            except (ValueError,TypeError,TimeoutError):
                return self.respond(400,b'{"error":"Invalid callback."}')
            request=Request(f"http://127.0.0.1:{target_port}"+expected,data=payload,headers={"Content-Type":"application/json"})
            try:
                with urlopen(request,timeout=45) as response:
                    return self.respond(response.status,response.read(100000))
            except HTTPError as error:
                with error:
                    return self.respond(error.code,error.read(100000))
            except (URLError,TimeoutError,OSError):
                return self.respond(503,b'{"error":"Callback service unavailable. Retry later."}')
    return Relay

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--listen-port",type=int,default=5192)
    parser.add_argument("--target-port",type=int,default=3010)
    parser.add_argument("--cloudflared",default=str(ROOT/".qa-tools/bin/cloudflared"))
    args=parser.parse_args()
    values=dotenv_values(ENV_FILE,interpolate=False)
    if values.get("PAYMENT_MODE")=="daraja-live":
        raise SystemExit("Temporary tunnels are for sandbox only.")
    secret=values.get("MPESA_CALLBACK_SECRET") or ""
    if len(secret)<32:
        raise SystemExit("Generate a private callback secret before starting.")
    if not Path(args.cloudflared).is_file():
        raise SystemExit("Install the verified official cloudflared binary first.")
    http=ThreadingHTTPServer(("127.0.0.1",args.listen_port),make_handler(secret,args.target_port))
    thread=threading.Thread(target=http.serve_forever,daemon=True);thread.start()
    tunnel=subprocess.Popen([args.cloudflared,"tunnel","--no-autoupdate","--protocol","http2","--url",f"http://127.0.0.1:{args.listen_port}"],
                            stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    ready=threading.Event()
    public=[]
    def read():
        for line in tunnel.stdout:
            match=re.search(r"https://[a-z0-9-]+\.trycloudflare\.com",line)
            if match and not public:
                public.append(match[0]);ready.set()
    reader=threading.Thread(target=read,daemon=True);reader.start()
    def stop(*_):
        raise KeyboardInterrupt()
    signal.signal(signal.SIGTERM,stop)
    saved_url=None
    try:
        deadline=time.time()+90
        while not ready.wait(.25):
            if tunnel.poll() is not None or time.time()>deadline:
                raise RuntimeError("Temporary tunnel did not become ready.")
        saved_url=public[0]+"/api/mpesa/callback"
        set_key(ENV_FILE,"MPESA_CALLBACK_URL",saved_url,quote_mode="always")
        ENV_FILE.chmod(0o600)
        status=ROOT/".qa-tools/sandbox-callback.json"
        status.write_text(json.dumps({"publicOrigin":public[0],"targetPort":args.target_port,"pid":os.getpid()}))
        status.chmod(0o600)
        print("Sandbox callback-only tunnel ready: "+public[0],flush=True)
        print("Callback base saved privately. Keep this process running; the URL is temporary.",flush=True)
        while tunnel.poll() is None:
            time.sleep(.5)
    except KeyboardInterrupt:
        pass
    except Exception:
        print("Callback tunnel could not start. No app pages or credentials were exposed.",flush=True)
    finally:
        if tunnel.poll() is None:
            tunnel.terminate()
            try:tunnel.wait(timeout=10)
            except subprocess.TimeoutExpired:
                tunnel.kill();tunnel.wait()
        http.shutdown();http.server_close();thread.join()
        if saved_url and dotenv_values(ENV_FILE,interpolate=False).get("MPESA_CALLBACK_URL")==saved_url:
            set_key(ENV_FILE,"MPESA_CALLBACK_URL","",quote_mode="always")
        if tunnel.stdout:
            tunnel.stdout.close()

if __name__=="__main__":
    main()
