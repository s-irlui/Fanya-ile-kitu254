"""Fanya ile kitu 254 API. Run with Python 3.10+; persistent SQLite transactions."""
import base64
import html
import ipaddress
import sys
import features
import admin
import hashlib
import hmac
import mimetypes
import json
import os
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager, closing
from datetime import datetime, timezone
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, unquote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
# Entry points load local settings; explicitly supplied process variables take priority.
from dotenv import load_dotenv
load_dotenv(ROOT.parent / ".env", override=False)
DB_PATH = Path(os.getenv("DATABASE_PATH", str(ROOT / "data/app.sqlite3")))
MODE = os.getenv("PAYMENT_MODE", "disabled")
ORIGIN = os.getenv("APP_ORIGIN", "http://localhost:5173").rstrip("/")
FEE_BPS = int(os.getenv("PLATFORM_FEE_BPS", "0"))
assert MODE in ("disabled", "simulation", "daraja-sandbox", "daraja-live")
assert 0 <= FEE_BPS <= 10000

def security_headers():
    return [
      ("X-Content-Type-Options","nosniff"),
      ("Referrer-Policy","strict-origin-when-cross-origin"),
      ("X-Frame-Options","DENY"),
      ("Permissions-Policy","camera=(), microphone=(), geolocation=()"),
      ("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' https: http: data:; font-src 'self' data: https:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
    ]

def validate_config():
    parsed=urlsplit(ORIGIN)
    if parsed.scheme not in ("http","https") or not parsed.netloc or parsed.path or parsed.query or parsed.fragment or parsed.username:
        raise RuntimeError("APP_ORIGIN must be an exact http(s) origin, such as http://localhost:5173.")
    if MODE == "daraja-live" and parsed.scheme != "https":
        raise RuntimeError("Live payments require an HTTPS APP_ORIGIN.")


def allowed_request_origin(origin):
    if not origin or origin == ORIGIN:
        return True
    if MODE == "daraja-live":
        return False
    # Development-only exact origins, never wildcards or arbitrary public sites.
    if origin not in os.getenv("DEV_ALLOWED_ORIGINS","").split(","):
        return False
    try:
        parsed=urlsplit(origin)
        valid_host=parsed.hostname == "localhost" or (
            ipaddress.ip_address(parsed.hostname).is_private if parsed.hostname else False)
        return bool(parsed.scheme == "http" and valid_host and not parsed.username
                    and not parsed.password and not parsed.path and not parsed.query
                    and not parsed.fragment and parsed.port == urlsplit(ORIGIN).port)
    except ValueError:
        return False


def stamp():
    return datetime.now(timezone.utc).isoformat()

def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()

def password_hash(value, salt=None):
    salt = salt or secrets.token_hex(16)
    return salt + ":" + hashlib.pbkdf2_hmac("sha256", value.encode(), salt.encode(), 260000).hex()

def password_ok(value, stored):
    return hmac.compare_digest(password_hash(value, stored.split(":")[0]), stored)

class Problem(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message

def require(condition, message, status=400):
    if not condition:
        raise Problem(status, message)

def phone(value):
    value = re.sub(r"[\s+-]", "", str(value))
    if value.startswith("0"):
        value = "254" + value[1:]
    require(bool(re.fullmatch(r"254[17]\d{8}", value)), "Enter a valid Kenyan mobile number.")
    return value

def text(body, key, limit=240):
    value = body.get(key, "")
    require(isinstance(value, str), key + " must be text.")
    return value.strip()[:limit]

def strong_password(value):
    require(isinstance(value, str) and 8 <= len(value) <= 256 and re.search(r"\d", value),
            "Password needs 8–256 characters and a number.")
    return value

@contextmanager
def database():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH, timeout=20)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        db.execute("BEGIN IMMEDIATE")
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()

def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DB_PATH)) as db, db:
        db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS users (
          id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, email TEXT UNIQUE NOT NULL,
          password TEXT NOT NULL, phone TEXT NOT NULL, profile TEXT NOT NULL, created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sessions (
          token TEXT PRIMARY KEY, user_id TEXT REFERENCES users(id) ON DELETE CASCADE, expires REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS tips (
          id TEXT PRIMARY KEY, creator_id TEXT REFERENCES users(id), amount INTEGER NOT NULL CHECK(amount>0),
          fee INTEGER NOT NULL, name TEXT NOT NULL, message TEXT NOT NULL, phone TEXT NOT NULL,
          anonymous INTEGER NOT NULL, status TEXT NOT NULL, receipt TEXT UNIQUE, checkout TEXT UNIQUE,
          token TEXT NOT NULL, request_key TEXT UNIQUE NOT NULL, created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS withdrawals (
          id TEXT PRIMARY KEY, user_id TEXT REFERENCES users(id), amount INTEGER NOT NULL CHECK(amount>=500),
          phone TEXT NOT NULL, status TEXT NOT NULL, receipt TEXT UNIQUE, request_key TEXT NOT NULL,
          created TEXT NOT NULL, UNIQUE(user_id,request_key));
        CREATE TABLE IF NOT EXISTS resets (
          token TEXT PRIMARY KEY, user_id TEXT REFERENCES users(id) ON DELETE CASCADE, expires REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS rate_limits (bucket TEXT PRIMARY KEY, hits INTEGER, expires REAL);
        """)
        features.init(db)
        previous = db.execute("SELECT value FROM metadata WHERE key='payment_mode'").fetchone()
        has_payments = db.execute("SELECT COUNT(*) FROM tips").fetchone()[0] > 0
        if MODE != "disabled":
            if previous and previous[0] != MODE and has_payments:
                raise RuntimeError("Payment mode differs from this database. Use a separate DATABASE_PATH for simulation, sandbox and live funds.")
            db.execute("INSERT OR REPLACE INTO metadata VALUES('payment_mode',?)", (MODE,))

def public_user(row, private=False):
    result = json.loads(row["profile"])
    result.update(id=row["id"], username=row["username"], createdAt=row["created"])
    if private:
        result.update(email=row["email"], phone=row["phone"])
    else:
        result.pop("notifications", None)
        result.pop("termsAcceptedAt", None)
    return result

def public_stats(db, uid):
    value = stats(db, uid)
    return {"total": value["total"], "count": value["count"]}

def stats(db, uid):
    total, net, count = db.execute(
        "SELECT COALESCE(SUM(amount),0),COALESCE(SUM(amount-fee),0),COUNT(*) FROM tips WHERE creator_id=? AND status='paid' AND id NOT IN (SELECT tip_id FROM refunds WHERE status IN ('requested','paid'))",
        (uid,)).fetchone()
    reserved = db.execute(
        "SELECT COALESCE(SUM(amount),0) FROM withdrawals WHERE user_id=? AND status IN ('requested','paid')", (uid,)).fetchone()[0]
    reserved += db.execute("SELECT COALESCE(SUM(amount),0) FROM closure_payouts WHERE user_id=? AND status IN ('requested','paid')",(uid,)).fetchone()[0]
    balance = net - reserved
    return dict(total=total, net=net, count=count, balance=balance, withdrawable=balance if balance >= 500 else 0)

def safe_tip(row):
    return dict(id=row["id"], amount=row["amount"], fee=row["fee"], status=row["status"],
                supporterName="Anonymous" if row["anonymous"] else row["name"], message=row["message"],
                createdAt=row["created"], mpesaCode=row["receipt"])

def daraja(path, payload=None):
    key, secret = os.getenv("MPESA_CONSUMER_KEY"), os.getenv("MPESA_CONSUMER_SECRET")
    require(key and secret, "M-Pesa credentials are not configured.", 503)
    base = "https://api.safaricom.co.ke" if MODE == "daraja-live" else "https://sandbox.safaricom.co.ke"
    auth = base64.b64encode((key + ":" + secret).encode()).decode()
    try:
        with urlopen(Request(base + "/oauth/v1/generate?grant_type=client_credentials",
                             headers={"Authorization": "Basic " + auth}), timeout=15) as response:
            token = json.load(response)["access_token"]
        request = Request(base + path, data=json.dumps(payload).encode() if payload else None,
                          headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
        with urlopen(request, timeout=20) as response:
            return json.load(response)
    except Exception:
        raise Problem(502, "M-Pesa is temporarily unavailable. Check your payment status before retrying.")

def stk_fields():
    shortcode, passkey = os.getenv("MPESA_SHORTCODE"), os.getenv("MPESA_PASSKEY")
    require(shortcode and passkey, "M-Pesa shortcode and passkey are not configured.", 503)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return {"BusinessShortCode": shortcode, "Timestamp": timestamp,
            "Password": base64.b64encode((shortcode + passkey + timestamp).encode()).decode()}

def process_callback(db, body):
    cb = body["Body"]["stkCallback"]
    require(isinstance(cb.get("CheckoutRequestID"),str) and len(cb["CheckoutRequestID"]) <= 200
            and str(cb.get("ResultCode","")).lstrip("-").isdigit(),"Invalid callback.")
    row = db.execute("SELECT * FROM tips WHERE checkout=?", (cb["CheckoutRequestID"],)).fetchone()
    if row and row["status"] == "paid":
        return {"ResultCode":0,"ResultDesc":"Already processed"},200,None
    # Commit the authenticated result before any provider query. Safaricom may
    # deliver a callback once; a temporary query outage must not lose it.
    db.execute("""INSERT INTO callback_inbox(checkout,payload,created)
      VALUES(?,?,?) ON CONFLICT(checkout) DO UPDATE SET payload=excluded.payload""",
      (cb["CheckoutRequestID"],json.dumps(body),time.time()))
    db.commit()
    db.execute("BEGIN IMMEDIATE")
    if not row:
        return {"ResultCode":0,"ResultDesc":"Stored pending correlation"},200,None
    db.commit()
    try:
        verified = daraja("/mpesa/stkpushquery/v1/query", {**stk_fields(),"CheckoutRequestID":row["checkout"]})
    finally:
        db.execute("BEGIN IMMEDIATE")
    row = db.execute("SELECT * FROM tips WHERE id=?",(row["id"],)).fetchone()
    if row["status"] == "paid":
        return {"ResultCode":0,"ResultDesc":"Already processed"},200,None
    require(str(verified.get("ResultCode")) == str(cb["ResultCode"]), "Payment is awaiting verification.",503)
    if str(cb["ResultCode"]) == "0":
        values = {item["Name"]:item.get("Value") for item in cb["CallbackMetadata"]["Item"]}
        receipt = str(values.get("MpesaReceiptNumber") or "")
        require(str(values.get("Amount")) in (str(row["amount"]),str(float(row["amount"])))
                and phone(values.get("PhoneNumber")) == row["phone"] and 1 <= len(receipt) <= 100,
                "Payment details did not match.",409)
        db.execute("UPDATE tips SET status='paid',receipt=? WHERE id=?", (receipt,row["id"]))
    else:
        db.execute("UPDATE tips SET status='failed' WHERE id=? AND status IN ('pending','review')", (row["id"],))
    db.execute("DELETE FROM callback_inbox WHERE checkout=?", (cb["CheckoutRequestID"],))
    features.audit(sys.modules[__name__],db,"payment:callback",row["id"],str(cb["ResultCode"]))
    return {"ResultCode":0,"ResultDesc":"Accepted"},200,None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass  # Never log callback secrets, phone numbers, session or reset tokens.

    def respond(self, status, body, cookie=None, content_type="application/json"):
        payload = json.dumps(body).encode() if content_type == "application/json" else body
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        for name, value in security_headers():
            self.send_header(name,value)
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(payload)

    def cookie(self, token, max_age=604800):
        secure = "; Secure" if ORIGIN.startswith("https://") else ""
        return f"fk254_session={token}; HttpOnly; SameSite=Lax; Path=/; Max-Age={max_age}{secure}"

    def session(self, db):
        cookies = SimpleCookie()
        cookies.load(self.headers.get("Cookie", ""))
        token = cookies.get("fk254_session")
        require(token is not None, "Please sign in.", 401)
        user = db.execute("""SELECT users.* FROM users JOIN sessions ON users.id=sessions.user_id
                             WHERE sessions.token=? AND sessions.expires>?""",
                          (digest(token.value), time.time())).fetchone()
        require(user is not None, "Your session expired. Please sign in.", 401)
        require(features.state(db,user["id"])["state"] != "closed", "This account is closed.",403)
        return user

    def new_session(self, db, uid):
        token = secrets.token_urlsafe(32)
        db.execute("DELETE FROM sessions WHERE expires<?", (time.time(),))
        db.execute("INSERT INTO sessions VALUES(?,?,?)", (digest(token), uid, time.time() + 604800))
        return token

    def request_ip(self):
        address = self.client_address[0]
        try:
            trusted = [ipaddress.ip_network(value.strip()) for value in os.getenv("TRUSTED_PROXY_NETWORKS","").split(",") if value.strip()]
            if any(ipaddress.ip_address(address) in network for network in trusted):
                address = str(ipaddress.ip_address(self.headers.get("X-Real-IP",address)))
        except ValueError:
            pass
        return address

    def limit(self, db, kind, maximum=30):
        bucket = kind + ":" + self.request_ip()
        now = time.time()
        db.execute("DELETE FROM rate_limits WHERE expires<?", (now,))
        db.execute("INSERT INTO rate_limits VALUES(?,0,?) ON CONFLICT(bucket) DO NOTHING", (bucket, now+60))
        db.execute("UPDATE rate_limits SET hits=hits+1 WHERE bucket=?", (bucket,))
        hits = db.execute("SELECT hits FROM rate_limits WHERE bucket=?", (bucket,)).fetchone()[0]
        # Commit before raising so invalid requests also consume their quota.
        db.commit()
        db.execute("BEGIN IMMEDIATE")
        require(hits <= maximum, "Too many requests. Try again in a minute.", 429)

    def do_GET(self):
        asset = re.fullmatch(r"/api/assets/([a-f0-9]{32})",urlsplit(self.path).path)
        if asset:
            with database() as db:
                row = db.execute("""SELECT assets.data FROM assets JOIN account_state a ON a.user_id=assets.user_id
                    WHERE assets.id=? AND a.state='active'""",(asset[1],)).fetchone()
            return self.respond(200,row["data"],content_type="image/jpeg") if row else self.respond(404,{"error":"Photo not found."})
        if not urlsplit(self.path).path.startswith("/api/"):
            public = (ROOT.parent / "frontend/dist").resolve()
            relative = unquote(urlsplit(self.path).path).lstrip("/")
            file = (public / (relative or "index.html")).resolve()
            if not file.is_relative_to(public):
                return self.respond(403, {"error": "Forbidden"})
            if not file.is_file():
                file = public / "index.html"
            if not file.is_file():
                return self.respond(404, {"error": "Build the frontend first, or use the Vite development server."})
            if file.name == "index.html":
                document = file.read_text(encoding="utf-8")
                match = re.fullmatch(r"/u/([a-z0-9_]+)",urlsplit(self.path).path)
                if match:
                    with database() as db:
                        user = db.execute("SELECT * FROM users WHERE username=?",(match[1],)).fetchone()
                        if user and features.state(db,user["id"])["state"] == "active":
                            profile = public_user(user)
                            title = html.escape("Support "+profile["displayName"]+" | Fanya ile kitu254",quote=True)
                            description = html.escape(profile.get("bio") or "Support Kenyan creativity with M-Pesa.",quote=True)
                            link = html.escape(ORIGIN+"/u/"+user["username"],quote=True)
                            avatar = profile.get("avatar","")
                            if avatar.startswith("/api/assets/"):
                                avatar = ORIGIN+avatar
                            tags = f'<meta property="og:type" content="profile"><meta property="og:title" content="{title}"><meta property="og:description" content="{description}"><meta property="og:url" content="{link}"><meta name="twitter:card" content="summary">'
                            if avatar:
                                tags += '<meta property="og:image" content="'+html.escape(avatar,quote=True)+'">'
                            document = document.replace("</head>",tags+"</head>")
                return self.respond(200,document.encode(),content_type="text/html; charset=utf-8")
            return self.respond(200, file.read_bytes(), content_type=mimetypes.guess_type(file.name)[0] or "application/octet-stream")
        self.dispatch()

    def do_POST(self):
        self.dispatch()

    def do_PUT(self):
        self.dispatch()

    def dispatch(self):
        try:
            path = urlsplit(self.path).path
            self.body = {}
            if self.command in ("POST", "PUT"):
                origin = self.headers.get("Origin")
                require(allowed_request_origin(origin), "Request origin is not allowed.", 403)
                size = int(self.headers.get("Content-Length", "0"))
                require(0 <= size <= (1500000 if path == "/api/me/avatar" else 100000), "Request is too large.", 413)
                require(self.headers.get("Content-Type", "").split(";")[0] == "application/json",
                        "Send JSON requests.", 415)
                self.body = json.loads(self.rfile.read(size) or b"{}")
                require(isinstance(self.body, dict), "Expected a JSON object.")
            with database() as db:
                extended = features.callback(sys.modules[__name__],db,path,self.body) if self.command == "POST" else None
                if extended is None:
                    extended = admin.route(sys.modules[__name__],self,db,path)
                if extended is None:
                    extended = features.route(sys.modules[__name__],self,db,path)
                result, status, cookie = extended if extended is not None else self.route(db, path)
                if self.command in ("POST","PUT"):
                    features.notifications(sys.modules[__name__],db)
            # Transaction commits before reporting success.
            self.respond(status, result, cookie)
        except Problem as error:
            self.respond(error.status, {"error": error.message})
        except (ValueError, TypeError, KeyError):
            self.respond(400, {"error": "Invalid request data."})
        except sqlite3.IntegrityError:
            self.respond(409, {"error": "That username, email or transaction reference already exists."})
        except Exception as error:
            print(json.dumps({"event":"request_error","type":type(error).__name__}),file=sys.stderr,flush=True)
            self.respond(500, {"error": "An unexpected error occurred. Please try again."})

    def route(self, db, path):
        body, method = self.body, self.command
        if method == "GET" and path == "/api/health":
            return {"ok": True, "paymentMode": MODE, "database": "ok"}, 200, None
        if method == "GET" and path == "/api/config":
            return {"paymentMode": MODE, "shareOrigin": ORIGIN, "unitPrice": 50, "minimumWithdrawal": 500,
                    "platformFeeBps": FEE_BPS, "passwordResetEnabled": bool(os.getenv("SMTP_HOST")) or MODE == "simulation"}, 200, None

        if method == "POST" and path in ("/api/auth/signup", "/api/auth/login"):
            self.limit(db, "auth", 15)
            email = text(body, "email", 254).lower()
            password = body.get("password", "")
            require(isinstance(password, str) and len(password) <= 256, "Invalid password.")
            if path.endswith("signup"):
                username = text(body, "username", 24).lower()
                require(re.fullmatch(r"[a-z0-9_]{3,24}", username), "Username must be 3–24 letters, numbers or underscores.")
                require(re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email), "Enter a valid email.")
                name = text(body, "displayName", 80)
                require(len(name) >= 2, "Enter your display name.")
                require(body.get("termsAccepted") is True, "Accept the terms to create an account.")
                uid = secrets.token_hex(16)
                profile = dict(displayName=name, bio="", category="Content Creator", location="Kenya",
                               avatar="", website="", instagram="", notifications={"support": True, "withdrawals": True, "updates": False},
                               termsAcceptedAt=stamp())
                db.execute("INSERT INTO users VALUES(?,?,?,?,?,?,?)",
                           (uid, username, email, password_hash(strong_password(password)), phone(body.get("phone")),
                            json.dumps(profile), stamp()))
                user = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
            else:
                user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
                # Perform a hash on unknown users too.
                valid = password_ok(password, user["password"] if user else password_hash("invalid0"))
                if user:
                    require(features.state(db,user["id"])["state"] != "closed", "Email or password is incorrect.",401)
                require(user and valid, "Email or password is incorrect.", 401)
            features.state(db,user["id"])
            token = self.new_session(db, user["id"])
            return {"user": {**public_user(user, True), **features.private_state(db,user)}}, 201 if path.endswith("signup") else 200, self.cookie(token)

        if method == "POST" and path == "/api/auth/logout":
            cookies = SimpleCookie()
            cookies.load(self.headers.get("Cookie", ""))
            if "fk254_session" in cookies:
                db.execute("DELETE FROM sessions WHERE token=?", (digest(cookies["fk254_session"].value),))
            return {"ok": True}, 200, self.cookie("", 0)

        if path == "/api/me":
            user = self.session(db)
            if method == "GET":
                tips = [safe_tip(row) for row in db.execute("SELECT * FROM tips WHERE creator_id=? ORDER BY created DESC", (user["id"],))]
                withdrawals = [dict(row) for row in db.execute("SELECT * FROM withdrawals WHERE user_id=? ORDER BY created DESC", (user["id"],))]
                return {"user": {**public_user(user, True), **features.private_state(db,user)}, "stats": stats(db, user["id"]),
                        "tips": tips, "withdrawals": withdrawals, "paymentMode": MODE}, 200, None
            if method == "PUT":
                profile = json.loads(user["profile"])
                for key, limit in (("displayName",80),("bio",240),("category",40),("location",60),("website",500),("instagram",100),("avatar",500)):
                    if key in body:
                        profile[key] = text(body, key, limit)
                require(len(profile["displayName"]) >= 2, "Display name is required.")
                require(not profile["instagram"] or re.fullmatch(r"@?[a-zA-Z0-9_.]{1,30}",profile["instagram"]),
                        "Enter an Instagram username, not a URL.")
                for key in ("website", "avatar"):
                    require(not profile[key] or re.match(r"^https?://", profile[key])
                            or (key == "avatar" and re.fullmatch(r"/api/assets/[a-f0-9]{32}",profile[key])
                                and db.execute("SELECT 1 FROM assets WHERE id=? AND user_id=?",(profile[key].rsplit("/",1)[1],user["id"])).fetchone()),
                            key + " must use http or https, or your uploaded photo.")
                if "notifications" in body:
                    require(isinstance(body["notifications"], dict), "Invalid notifications.")
                    profile["notifications"] = {key: body["notifications"].get(key) is True for key in ("support","withdrawals","updates")}
                username = text(body, "username", 24).lower() if "username" in body else user["username"]
                require(re.fullmatch(r"[a-z0-9_]{3,24}", username), "Invalid username.")
                # Account and payout changes require the current password.
                sensitive = any(key in body and body[key] != user[key] for key in ("email", "phone")) or bool(body.get("newPassword"))
                if sensitive:
                    require(password_ok(str(body.get("currentPassword","")), user["password"]), "Current password is required for account changes.", 403)
                email = text(body,"email",254).lower() if "email" in body else user["email"]
                require(re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email), "Enter a valid email.")
                password = password_hash(strong_password(body["newPassword"])) if body.get("newPassword") else user["password"]
                mobile = phone(body["phone"]) if "phone" in body else user["phone"]
                db.execute("UPDATE users SET username=?,email=?,password=?,phone=?,profile=? WHERE id=?",
                           (username,email,password,mobile,json.dumps(profile),user["id"]))
                cookie = None
                if body.get("newPassword"):
                    db.execute("DELETE FROM sessions WHERE user_id=?", (user["id"],))
                    cookie = self.cookie(self.new_session(db,user["id"]))
                if mobile != user["phone"]:
                    db.execute("UPDATE account_state SET phone_verified=NULL WHERE user_id=?",(user["id"],))
                if email != user["email"]:
                    db.execute("UPDATE account_state SET email_verified=NULL WHERE user_id=?",(user["id"],))
                if mobile != user["phone"] or email != user["email"]:
                    db.execute("DELETE FROM verification WHERE user_id=?",(user["id"],))
                updated = db.execute("SELECT * FROM users WHERE id=?", (user["id"],)).fetchone()
                return {"user": {**public_user(updated,True), **features.private_state(db,updated)}}, 200, cookie

        if method == "GET" and path == "/api/creators":
            return {"creators": [{**public_user(row), "stats": public_stats(db,row["id"])} for row in db.execute("SELECT users.* FROM users JOIN account_state a ON a.user_id=users.id WHERE a.state='active' ORDER BY users.created DESC")]}, 200, None
        match = re.fullmatch(r"/api/creators/([a-z0-9_]+)(/tips)?", path)
        if match:
            user = db.execute("SELECT * FROM users WHERE username=?", (match[1],)).fetchone()
            require(user and features.state(db,user["id"])["state"] == "active", "Creator not found.",404)
            if method == "GET" and not match[2]:
                tips = [safe_tip(row) for row in db.execute("SELECT * FROM tips WHERE creator_id=? AND status='paid' ORDER BY created DESC LIMIT 20", (user["id"],))]
                for tip in tips:
                    tip.pop("mpesaCode",None)
                return {"creator": public_user(user), "stats": public_stats(db,user["id"]), "tips": tips}, 200, None
            if method == "POST" and match[2]:
                self.limit(db,"checkout",20)
                require(MODE != "disabled", "Payments are not configured yet.",503)
                amount = body.get("amount")
                require(type(amount) is int and 10 <= amount <= 150000, "Amount must be a whole number from KES 10 to 150,000.")
                mobile = phone(body.get("phone"))
                key = text(body,"requestKey",100)
                require(len(key) >= 16, "A checkout request key is required.")
                token = self.headers.get("X-Checkout-Token","")
                require(32 <= len(token) <= 200, "A checkout token is required.")
                scoped = digest(match[1] + ":" + key)
                previous = db.execute("SELECT * FROM tips WHERE request_key=?", (scoped,)).fetchone()
                if previous:
                    require(previous["amount"] == amount and previous["phone"] == mobile, "Request key already used for another payment.",409)
                    require(hmac.compare_digest(previous["token"],digest(self.headers.get("X-Checkout-Token",""))), "This checkout already exists. Use its original status token.",409)
                    return {"tip": safe_tip(previous), "checkoutToken":token, "paymentMode": MODE}, 200, None
                tid = secrets.token_hex(16)
                db.execute("INSERT INTO tips VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           (tid,user["id"],amount,(amount*FEE_BPS+5000)//10000,
                            text(body,"supporterName",60) or "Anonymous",text(body,"message",240),mobile,
                            int(body.get("anonymous") is True),"pending",None,None,digest(token),scoped,stamp()))
                if MODE.startswith("daraja"):
                    callback = os.getenv("MPESA_CALLBACK_URL","")
                    require(callback.startswith("https://") and len(os.getenv("MPESA_CALLBACK_SECRET","")) >= 32,
                            "Configure HTTPS callback URL and a callback secret of at least 32 characters.",503)
                    fields = stk_fields()
                    db.commit()  # Keep an audit record even if the provider request times out.
                    try:
                        result = daraja("/mpesa/stkpush/v1/processrequest", {
                        **fields,"TransactionType":os.getenv("MPESA_TRANSACTION_TYPE","CustomerPayBillOnline"),
                        "Amount":amount,"PartyA":mobile,"PartyB":fields["BusinessShortCode"],"PhoneNumber":mobile,
                        "CallBackURL":callback.rstrip("/")+"/"+os.environ["MPESA_CALLBACK_SECRET"],
                        "AccountReference":"FK254"+tid[:7],"TransactionDesc":"Creator support"})
                        require(str(result.get("ResponseCode")) == "0" and result.get("CheckoutRequestID"), "M-Pesa could not accept the request.",502)
                        db.execute("BEGIN IMMEDIATE")
                        db.execute("UPDATE tips SET checkout=? WHERE id=?", (result["CheckoutRequestID"],tid))
                    except Problem:
                        if not db.in_transaction:
                            db.execute("BEGIN IMMEDIATE")
                        db.execute("UPDATE tips SET status='review' WHERE id=?", (tid,))
                        row = db.execute("SELECT * FROM tips WHERE id=?", (tid,)).fetchone()
                        return {"tip":safe_tip(row),"checkoutToken":token,"paymentMode":MODE,
                                "notice":"The provider response was uncertain. Do not pay again; contact support with this checkout ID: "+tid},201,None
                tip = db.execute("SELECT * FROM tips WHERE id=?", (tid,)).fetchone()
                return {"tip":safe_tip(tip),"checkoutToken":token,"paymentMode":MODE},201,None

        match = re.fullmatch(r"/api/tips/([a-f0-9]+)(/simulate)?",path)
        if match:
            row = db.execute("SELECT * FROM tips WHERE id=?", (match[1],)).fetchone()
            require(row and hmac.compare_digest(row["token"],digest(self.headers.get("X-Checkout-Token",""))), "Checkout not found.",404)
            if method == "POST" and match[2]:
                require(MODE == "simulation", "Simulation is disabled.",403)
                require(body.get("outcome") in ("paid","failed"),"Choose paid or failed.")
                if row["status"] == "pending":
                    db.execute("UPDATE tips SET status=?,receipt=? WHERE id=?",
                               (body["outcome"],"SIM-"+secrets.token_hex(8) if body["outcome"]=="paid" else None,row["id"]))
            elif method != "GET" or match[2]:
                raise Problem(404,"Route not found.")
            return {"tip":safe_tip(db.execute("SELECT * FROM tips WHERE id=?", (row["id"],)).fetchone())},200,None

        if method == "POST" and path.startswith("/api/mpesa/callback/"):
            secret = os.getenv("MPESA_CALLBACK_SECRET","")
            require(MODE.startswith("daraja") and len(secret)>=32 and hmac.compare_digest(path.rsplit("/",1)[-1],secret), "Not found.",404)
            return process_callback(db,body)

        if method == "POST" and path == "/api/withdrawals":
            user = self.session(db)
            self.limit(db,"withdrawal",10)
            require(MODE != "disabled","Withdrawals are not configured.",503)
            require(features.state(db,user["id"])["state"] in ("active","closing"),"Withdrawals are restricted. Contact support.",403)
            amount, key = body.get("amount"), text(body,"requestKey",100)
            require(type(amount) is int and amount >= 500, "Minimum withdrawal is KES 500.")
            require(len(key) >= 16,"A request key is required.")
            existing = db.execute("SELECT * FROM withdrawals WHERE user_id=? AND request_key=?", (user["id"],key)).fetchone()
            if existing:
                require(existing["amount"] == amount, "Request key already used.",409)
                return {"withdrawal":dict(existing)},200,None
            require(password_ok(str(body.get("password","")),user["password"]), "Enter your current password to withdraw.",403)
            if MODE.startswith("daraja"):
                verified = features.private_state(db,user)
                require(verified["emailVerified"] and verified["phoneVerified"], "Verify your email and payout phone in Account protection before withdrawing.",403)
            require(amount <= stats(db,user["id"])["balance"], "Insufficient available balance.",409)
            wid = secrets.token_hex(16)
            db.execute("INSERT INTO withdrawals VALUES(?,?,?,?,?,?,?,?)",
                       (wid,user["id"],amount,user["phone"],"requested",None,key,stamp()))
            return {"withdrawal":dict(db.execute("SELECT * FROM withdrawals WHERE id=?", (wid,)).fetchone())},201,None

        match = re.fullmatch(r"/api/withdrawals/([a-f0-9]+)/simulate",path)
        if method == "POST" and match:
            require(MODE == "simulation","Simulation is disabled.",403)
            user = self.session(db)
            row = db.execute("SELECT * FROM withdrawals WHERE id=? AND user_id=?", (match[1],user["id"])).fetchone()
            require(row,"Withdrawal not found.",404)
            require(body.get("outcome") in ("paid","failed"),"Choose paid or failed.")
            if row["status"] == "requested":
                db.execute("UPDATE withdrawals SET status=?,receipt=? WHERE id=?",
                           (body["outcome"],"SIM-"+secrets.token_hex(8) if body["outcome"]=="paid" else None,row["id"]))
            return {"ok":True},200,None

        if method == "POST" and path == "/api/auth/forgot-password":
            self.limit(db,"reset",5)
            require(os.getenv("SMTP_HOST") or MODE=="simulation","Password recovery is not configured yet.",503)
            user = db.execute("SELECT * FROM users WHERE email=?", (text(body,"email",254).lower(),)).fetchone()
            if user:
                token = secrets.token_urlsafe(32)
                db.execute("DELETE FROM resets WHERE user_id=?", (user["id"],))
                db.execute("INSERT INTO resets VALUES(?,?,?)", (digest(token),user["id"],time.time()+1800))
                link = ORIGIN + "/reset-password#"+token
                if os.getenv("SMTP_HOST"):
                    features.enqueue(sys.modules[__name__],db,"reset:"+secrets.token_hex(16),user["id"],
                                     "email",user["email"],"Reset your Fanya ile kitu 254 password",
                                     "Reset your password within 30 minutes: "+link)
                else:
                    outbox = DB_PATH.parent / "reset-outbox.txt"
                    outbox.write_text(link,encoding="utf-8")
                    outbox.chmod(0o600)
            return {"message":"If that account exists, a reset link has been sent."},200,None
        if method == "POST" and path == "/api/auth/reset-password":
            self.limit(db,"reset-use",10)
            row = db.execute("SELECT * FROM resets WHERE token=? AND expires>?", (digest(text(body,"token",200)),time.time())).fetchone()
            require(row,"Reset link is invalid or expired.")
            db.execute("UPDATE users SET password=? WHERE id=?", (password_hash(strong_password(body.get("password"))),row["user_id"]))
            db.execute("DELETE FROM resets WHERE user_id=?", (row["user_id"],))
            db.execute("DELETE FROM sessions WHERE user_id=?", (row["user_id"],))
            return {"ok":True},200,self.cookie("",0)
        raise Problem(404,"API route not found.")

if __name__ == "__main__":
    validate_config()
    init_db()
    print("Fanya ile kitu 254 API; payment mode:", MODE, flush=True)
    ThreadingHTTPServer((os.getenv("HOST","127.0.0.1"),int(os.getenv("PORT","3000"))),Handler).serve_forever()
