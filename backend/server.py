import base64
import hashlib
import hmac
import json
import mimetypes
import os
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
PUBLIC_DIR = PROJECT_ROOT / "frontend" / "public"
DATA_DIR = BACKEND_DIR / "data"
DB_PATH = DATA_DIR / "db.json"
PORT = int(os.environ.get("PORT", "3000"))
SODA_PRICE = 50
SESSION_DAYS = 7


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000)
    return f"{salt}:{base64.b64encode(digest).decode()}"


def verify_password(password, stored):
    try:
        salt, digest = stored.split(":", 1)
    except ValueError:
        return False
    candidate = hash_password(password, salt).split(":", 1)[1]
    return hmac.compare_digest(candidate, digest)


def ensure_db():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        return
    db = {
        "users": [{
            "id": "u_demo",
            "displayName": "Amani Muthoni",
            "username": "amani",
            "email": "amani@example.com",
            "phone": "0712345678",
            "passwordHash": hash_password("Password1!"),
            "avatar": "",
            "bio": "Afro-fusion singer, live performer, and Nairobi storyteller.",
            "category": "Musician",
            "location": "Nairobi",
            "socials": {},
            "createdAt": now_iso()
        }],
        "tips": [{
            "id": "tip_demo_1",
            "creatorId": "u_demo",
            "sodas": 4,
            "amount": 200,
            "supporterName": "Brian",
            "message": "Keep the tunes coming!",
            "phone": "0700000000",
            "anonymous": False,
            "status": "paid",
            "mpesaCode": "FK254DEMO1",
            "createdAt": (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()
        }],
        "sessions": []
    }
    write_db(db)


def read_db():
    ensure_db()
    return json.loads(DB_PATH.read_text(encoding="utf-8"))


def write_db(db):
    DB_PATH.write_text(json.dumps(db, indent=2), encoding="utf-8")


def public_user(user):
    return {
        "id": user["id"],
        "displayName": user.get("displayName", ""),
        "username": user.get("username", ""),
        "email": user.get("email", ""),
        "phone": user.get("phone", ""),
        "avatar": user.get("avatar", ""),
        "bio": user.get("bio", ""),
        "category": user.get("category", "Creator"),
        "location": user.get("location", "Kenya"),
        "socials": user.get("socials", {}),
        "createdAt": user.get("createdAt", "")
    }


def creator_stats(db, creator_id):
    tips = [tip for tip in db["tips"] if tip["creatorId"] == creator_id and tip.get("status") == "paid"]
    total = sum(tip["amount"] for tip in tips)
    return {"total": total, "count": len(tips), "sodas": sum(tip["sodas"] for tip in tips), "withdrawable": total if total >= 500 else 0}


def clean_username(value):
    value = str(value or "").strip().lower().lstrip("@")
    return re.sub(r"[^a-z0-9_]", "", value)


def valid_phone(value):
    return bool(re.match(r"^(?:\+?254|0)[17]\d{8}$", re.sub(r"\s+", "", str(value or ""))))


def session_user(handler, db):
    auth = handler.headers.get("Authorization", "")
    token = auth[7:] if auth.startswith("Bearer ") else ""
    if not token:
        return None
    current = datetime.now(timezone.utc)
    live_sessions = []
    matched = None
    for session in db.get("sessions", []):
        expires = datetime.fromisoformat(session["expiresAt"])
        if expires > current:
            live_sessions.append(session)
            if session["token"] == token:
                matched = session
    db["sessions"] = live_sessions
    if not matched:
        return None
    return next((user for user in db["users"] if user["id"] == matched["userId"]), None)


class Handler(BaseHTTPRequestHandler):
    server_version = "FanyaIleKitu254/1.0"

    def send_json(self, status, body):
        payload = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def send_error_json(self, status, message):
        self.send_json(status, {"error": message})

    def read_body(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length > 1_000_000:
            raise ValueError("Payload too large")
        if not length:
            return {}
        try:
            return json.loads(self.rfile.read(length).decode())
        except json.JSONDecodeError:
            raise ValueError("Invalid JSON")

    def do_GET(self):
        if self.path.startswith("/api/"):
            return self.handle_api()
        return self.serve_static()

    def do_HEAD(self):
        if self.path.startswith("/api/"):
            return self.send_json(200, {})
        return self.serve_static(head_only=True)

    def do_POST(self):
        return self.handle_api()

    def do_PUT(self):
        return self.handle_api()

    def handle_api(self):
        path = self.path.split("?", 1)[0]
        db = read_db()
        try:
            if self.command == "GET" and path == "/api/health":
                return self.send_json(200, {"ok": True, "name": "Fanya ile kitu254"})

            if self.command == "POST" and path == "/api/auth/signup":
                body = self.read_body()
                username = clean_username(body.get("username"))
                email = str(body.get("email", "")).strip().lower()
                password = str(body.get("password", ""))
                if len(str(body.get("displayName", "")).strip()) < 2:
                    return self.send_error_json(400, "Display name is required.")
                if not re.match(r"^[a-z0-9_]{3,24}$", username):
                    return self.send_error_json(400, "Username must be 3-24 letters, numbers, or underscores.")
                if not re.match(r"^\S+@\S+\.\S+$", email):
                    return self.send_error_json(400, "Valid email is required.")
                if not valid_phone(body.get("phone")):
                    return self.send_error_json(400, "Use a valid Kenyan M-Pesa phone number.")
                if len(password) < 8 or not re.search(r"\d", password):
                    return self.send_error_json(400, "Password must be at least 8 characters and include a number.")
                if any(user["username"] == username for user in db["users"]):
                    return self.send_error_json(409, "That username is already taken.")
                if any(user["email"] == email for user in db["users"]):
                    return self.send_error_json(409, "That email is already registered.")
                user = {"id": str(uuid.uuid4()), "displayName": body["displayName"].strip(), "username": username, "email": email, "phone": str(body["phone"]).strip(), "passwordHash": hash_password(password), "avatar": "", "bio": "", "category": "Creator", "location": "Kenya", "socials": {}, "createdAt": now_iso()}
                token = secrets.token_hex(32)
                db["users"].append(user)
                db["sessions"].append({"token": token, "userId": user["id"], "createdAt": now_iso(), "expiresAt": (datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)).isoformat()})
                write_db(db)
                return self.send_json(201, {"token": token, "user": public_user(user)})

            if self.command == "POST" and path == "/api/auth/login":
                body = self.read_body()
                email = str(body.get("email", "")).strip().lower()
                user = next((item for item in db["users"] if item["email"] == email), None)
                if not user or not verify_password(str(body.get("password", "")), user["passwordHash"]):
                    return self.send_error_json(401, "Invalid email or password.")
                token = secrets.token_hex(32)
                db["sessions"].append({"token": token, "userId": user["id"], "createdAt": now_iso(), "expiresAt": (datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)).isoformat()})
                write_db(db)
                return self.send_json(200, {"token": token, "user": public_user(user)})

            if self.command == "POST" and path == "/api/auth/logout":
                auth = self.headers.get("Authorization", "")
                token = auth[7:] if auth.startswith("Bearer ") else ""
                db["sessions"] = [session for session in db["sessions"] if session["token"] != token]
                write_db(db)
                return self.send_json(200, {"ok": True})

            if self.command == "GET" and path == "/api/me":
                user = session_user(self, db)
                if not user:
                    return self.send_error_json(401, "Login required.")
                write_db(db)
                tips = sorted([tip for tip in db["tips"] if tip["creatorId"] == user["id"]], key=lambda tip: tip["createdAt"], reverse=True)
                return self.send_json(200, {"user": public_user(user), "stats": creator_stats(db, user["id"]), "tips": tips})

            if self.command == "PUT" and path == "/api/me":
                user = session_user(self, db)
                if not user:
                    return self.send_error_json(401, "Login required.")
                body = self.read_body()
                username = clean_username(body.get("username", user["username"]))
                if not re.match(r"^[a-z0-9_]{3,24}$", username):
                    return self.send_error_json(400, "Username must be 3-24 letters, numbers, or underscores.")
                if any(item["username"] == username and item["id"] != user["id"] for item in db["users"]):
                    return self.send_error_json(409, "That username is already taken.")
                user["displayName"] = str(body.get("displayName") or user["displayName"]).strip()[:80]
                user["username"] = username
                if valid_phone(body.get("phone")):
                    user["phone"] = str(body["phone"]).strip()
                user["avatar"] = str(body.get("avatar", "")).strip()[:500]
                user["bio"] = str(body.get("bio", "")).strip()[:240]
                user["category"] = str(body.get("category", "Creator")).strip()[:40]
                user["location"] = str(body.get("location", "Kenya")).strip()[:40]
                write_db(db)
                return self.send_json(200, {"user": public_user(user), "stats": creator_stats(db, user["id"])})

            if self.command == "GET" and path == "/api/creators":
                creators = [{**public_user(user), "stats": creator_stats(db, user["id"])} for user in db["users"]]
                creators.sort(key=lambda user: user["stats"]["total"], reverse=True)
                return self.send_json(200, {"creators": creators})

            creator_match = re.match(r"^/api/creators/([a-z0-9_]+)$", path)
            if self.command == "GET" and creator_match:
                user = next((item for item in db["users"] if item["username"] == creator_match.group(1)), None)
                if not user:
                    return self.send_error_json(404, "Creator not found.")
                tips = [tip for tip in db["tips"] if tip["creatorId"] == user["id"] and tip.get("status") == "paid"]
                tips = sorted(tips, key=lambda tip: tip["createdAt"], reverse=True)[:12]
                safe_tips = [{"id": tip["id"], "sodas": tip["sodas"], "amount": tip["amount"], "supporterName": "Anonymous" if tip.get("anonymous") else tip["supporterName"], "message": tip.get("message", ""), "createdAt": tip["createdAt"]} for tip in tips]
                return self.send_json(200, {"creator": public_user(user), "stats": creator_stats(db, user["id"]), "tips": safe_tips})

            tip_match = re.match(r"^/api/creators/([a-z0-9_]+)/tips$", path)
            if self.command == "POST" and tip_match:
                user = next((item for item in db["users"] if item["username"] == tip_match.group(1)), None)
                if not user:
                    return self.send_error_json(404, "Creator not found.")
                body = self.read_body()
                sodas = int(body.get("sodas", 0))
                if sodas not in [1, 2, 3, 4, 5, 10]:
                    return self.send_error_json(400, "Choose 1, 2, 3, 4, 5, or 10 vitu.")
                if not valid_phone(body.get("phone")):
                    return self.send_error_json(400, "Use a valid M-Pesa phone number.")
                tip = {"id": str(uuid.uuid4()), "creatorId": user["id"], "sodas": sodas, "amount": sodas * SODA_PRICE, "supporterName": str(body.get("supporterName") or "Anonymous").strip()[:60] or "Anonymous", "message": str(body.get("message", "")).strip()[:180], "phone": str(body.get("phone")).strip(), "anonymous": bool(body.get("anonymous")), "status": "paid", "mpesaCode": "FK" + secrets.token_hex(4).upper(), "createdAt": now_iso()}
                db["tips"].append(tip)
                write_db(db)
                return self.send_json(201, {"tip": tip, "checkout": {"provider": "M-Pesa Sandbox", "text": f"Payment confirmed: {tip['mpesaCode']}"}})

            return self.send_error_json(404, "API route not found.")
        except Exception as exc:
            return self.send_error_json(400, str(exc) or "Request failed.")

    def serve_static(self, head_only=False):
        requested_path = unquote(self.path.split("?", 1)[0])
        if requested_path == "/":
            requested_path = "/index.html"
        file_path = (PUBLIC_DIR / requested_path.lstrip("/")).resolve()
        if not str(file_path).startswith(str(PUBLIC_DIR.resolve())):
            self.send_response(403)
            self.end_headers()
            return
        if not file_path.exists() or not file_path.is_file():
            file_path = PUBLIC_DIR / "index.html"
        content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
        payload = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        if not head_only:
            self.wfile.write(payload)

    def log_message(self, fmt, *args):
        print(f"{self.address_string()} - {fmt % args}")


if __name__ == "__main__":
    ensure_db()
    print(f"Fanya ile kitu254 running at http://localhost:{PORT}")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()







