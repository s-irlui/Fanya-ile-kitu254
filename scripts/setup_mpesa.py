"""Local-only credential entry. Never prints, returns or logs saved secrets."""
import argparse
import hmac
import json
import os
import re
import secrets
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env"

def bootstrap():
    python = ROOT / ".venv/bin/python"
    if python.is_file() and Path(sys.prefix).resolve() != python.parent.parent.resolve():
        os.execv(str(python), [str(python), str(Path(__file__).resolve()), *sys.argv[1:]])

def save_credentials(path, values):
    from dotenv import dotenv_values, set_key
    existing = dotenv_values(path, interpolate=False) if path.exists() else {}
    if existing.get("PAYMENT_MODE") == "daraja-live":
        raise ValueError("This helper configures sandbox credentials only. It will not replace live settings.")
    clean = {}
    for name in ("MPESA_CONSUMER_KEY","MPESA_CONSUMER_SECRET","MPESA_PASSKEY"):
        value = values.get(name, "")
        if not isinstance(value,str):
            raise ValueError("Enter the credential values shown in Daraja.")
        value = value.strip()
        if not value:
            value = existing.get(name) or ""
        if not 16 <= len(value) <= 8192 or "*" in value or any(char.isspace() for char in value):
            raise ValueError("Paste complete, unmasked credentials. Spaces and line breaks are not accepted.")
        clean[name] = value
    clean["MPESA_SHORTCODE"] = "174379"
    if not existing.get("MPESA_CALLBACK_SECRET"):
        clean["MPESA_CALLBACK_SECRET"] = secrets.token_hex(32)
    if not path.exists():
        descriptor = os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        os.close(descriptor)
    for name,value in clean.items():
        set_key(path,name,value,quote_mode="always")
    path.chmod(0o600)
    return {"saved":True,"shortcode":"174379","paymentMode":existing.get("PAYMENT_MODE","disabled"),
            "message":"Sandbox credentials saved privately. No payment has been sent. The HTTPS callback and sandbox connection checks are next."}

HTML = r"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Connect Daraja — Fanya ile kitu254</title><style nonce="NONCE">
*{box-sizing:border-box}body{margin:0;background:#f3f7f2;color:#152e23;font:16px/1.6 system-ui,sans-serif}main{max-width:620px;margin:48px auto;padding:28px}article{background:white;padding:32px;border:1px solid #d6e4d8;border-radius:24px;box-shadow:0 16px 50px #152e2308}small{font-weight:750;color:#14794d;letter-spacing:.1em}h1{font-size:34px;line-height:1.15;letter-spacing:-.04em;margin:18px 0}p{color:#52675a}label{display:grid;gap:8px;margin:22px 0;font-weight:650}input{font:inherit;border:1px solid #bfd3c5;border-radius:10px;padding:12px;min-width:0;width:100%}button{border:0;border-radius:10px;background:#14794d;color:white;padding:14px 20px;font:inherit;font-weight:700;cursor:pointer}button:disabled{opacity:.5;cursor:wait}.notice{background:#eff7ef;padding:16px;border-radius:12px;overflow-wrap:anywhere}.error{background:#fff0ed;color:#932d1e}a{color:#14794d}footer{font-size:13px;color:#647468;margin-top:24px}
</style><main><article><small>FANYA ILE KITU254</small><h1>Connect your Daraja sandbox.</h1><p>Copy the full values from your Daraja app into the fields below. They are saved in your private project configuration and are never sent through chat.</p><p class="notice"><strong>Sandbox shortcode: 174379</strong><br>This connects a test environment. It does not activate real-money payments.</p><form id="setup" autocomplete="off"><label>Consumer Key<input name="MPESA_CONSUMER_KEY" type="password" autocomplete="off" maxlength="8192" required></label><label>Consumer Secret<input name="MPESA_CONSUMER_SECRET" type="password" autocomplete="off" maxlength="8192" required></label><label>Passkey<input name="MPESA_PASSKEY" type="password" autocomplete="off" maxlength="8192" required></label><button id="save">Save credentials privately</button></form><p id="result" role="status" aria-live="polite"></p><footer>This setup page is available only on your computer. Real payments still need Safaricom production approval and a business shortcode. Keep your keys out of chat and screenshots.</footer></article></main><script nonce="NONCE">
const token=location.hash.slice(1);history.replaceState(null,"",location.pathname);
const form=document.querySelector("#setup"),result=document.querySelector("#result"),button=document.querySelector("#save");
if(!token){button.disabled=true;result.textContent="Open the complete setup link provided for this session."}
form.addEventListener("submit",async event=>{
 event.preventDefault();button.disabled=true;result.className="notice";result.textContent="Saving…";
 try{
  const response=await fetch("/credentials",{method:"POST",headers:{"Content-Type":"application/json","X-Setup-Token":token},body:JSON.stringify(Object.fromEntries(new FormData(form)))});
  const data=await response.json();if(!response.ok)throw new Error(data.error||"Could not save. Please try again.");
  form.reset();form.hidden=true;result.textContent=data.message;document.title="Credentials saved — Fanya ile kitu254";
 }catch(error){result.className="notice error";result.textContent=error.message;button.disabled=false}
});
</script></html>"""

def make_handler(path,token,nonce,port):
    expected_origin = "http://localhost:"+str(port)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*_):
            pass
        def respond(self,status,body,html=False):
            payload=body.encode() if html else json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type","text/html; charset=utf-8" if html else "application/json")
            self.send_header("Content-Length",str(len(payload)))
            self.send_header("Cache-Control","no-store")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Security-Policy",f"default-src 'none'; style-src 'nonce-{nonce}'; script-src 'nonce-{nonce}'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
            self.end_headers();self.wfile.write(payload)
        def host_allowed(self):
            return self.headers.get("Host") in ("localhost:"+str(port),"127.0.0.1:"+str(port))
        def do_GET(self):
            if not self.host_allowed() or self.path != "/":
                return self.respond(404,{"error":"Not found."})
            self.respond(200,HTML.replace("NONCE",nonce),html=True)
        def do_POST(self):
            if not self.host_allowed() or self.path != "/credentials":
                return self.respond(404,{"error":"Not found."})
            if self.headers.get("Origin") != expected_origin or not hmac.compare_digest(self.headers.get("X-Setup-Token",""),token):
                return self.respond(403,{"error":"Open the setup link for this session."})
            if self.headers.get("Content-Type") != "application/json":
                return self.respond(415,{"error":"Expected JSON."})
            try:
                length=int(self.headers.get("Content-Length","0"))
                if not 0<length<=32000:
                    return self.respond(413,{"error":"Invalid request size."})
                values=json.loads(self.rfile.read(length))
                if not isinstance(values,dict):
                    raise ValueError("Invalid setup data.")
                saved=save_credentials(path,values)
            except (ValueError,TypeError):
                return self.respond(400,{"error":"Use complete, unmasked sandbox credentials. Live configurations cannot be changed here."})
            except Exception:
                return self.respond(500,{"error":"Could not save the local configuration. No credentials were returned."})
            print("Sandbox credentials saved locally; no secret values logged.",flush=True)
            self.respond(200,saved)
    return Handler

def main():
    bootstrap()
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=5191)
    args=parser.parse_args()
    token,nonce=secrets.token_urlsafe(32),secrets.token_urlsafe(24)
    handler=make_handler(ENV_FILE,token,nonce,args.port)
    http=ThreadingHTTPServer(("127.0.0.1",args.port),handler)
    timer=threading.Timer(1200,http.shutdown);timer.daemon=True;timer.start()
    print(f"Private setup: http://localhost:{args.port}/#{token}",flush=True)
    try:
        http.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        timer.cancel();http.server_close()

if __name__=="__main__":
    main()
