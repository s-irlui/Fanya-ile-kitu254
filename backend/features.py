"""Account protection, support, insights and durable operational records."""
import base64
import io
import json
import os
import re
import secrets
import time
from datetime import datetime, timezone
from pathlib import Path

def init(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS account_roles(
      user_id TEXT PRIMARY KEY REFERENCES users(id), role TEXT NOT NULL CHECK(role IN ('admin','creator')));
    CREATE TABLE IF NOT EXISTS account_state(
      user_id TEXT PRIMARY KEY REFERENCES users(id), state TEXT NOT NULL DEFAULT 'active',
      email_verified TEXT, phone_verified TEXT, closed_at TEXT);
    INSERT OR IGNORE INTO account_state(user_id) SELECT id FROM users;
    CREATE TABLE IF NOT EXISTS verification(
      user_id TEXT REFERENCES users(id), kind TEXT, destination TEXT, token TEXT,
      expires REAL, attempts INTEGER DEFAULT 0, PRIMARY KEY(user_id,kind));
    CREATE TABLE IF NOT EXISTS outbox(
      id TEXT PRIMARY KEY, user_id TEXT REFERENCES users(id), channel TEXT, destination TEXT,
      subject TEXT, body TEXT, status TEXT DEFAULT 'queued', attempts INTEGER DEFAULT 0,
      next_at REAL DEFAULT 0, lease_until REAL DEFAULT 0, created TEXT);
    CREATE TABLE IF NOT EXISTS support_cases(
      id TEXT PRIMARY KEY, user_id TEXT REFERENCES users(id), email TEXT, category TEXT,
      reference TEXT, message TEXT, status TEXT DEFAULT 'open', reply TEXT DEFAULT '',
      created TEXT, updated TEXT);
    CREATE TABLE IF NOT EXISTS audit(
      id INTEGER PRIMARY KEY, event TEXT, reference TEXT, detail TEXT, created TEXT);
    CREATE TABLE IF NOT EXISTS daily_views(
      user_id TEXT REFERENCES users(id), day TEXT, views INTEGER DEFAULT 0,
      PRIMARY KEY(user_id,day));
    CREATE TABLE IF NOT EXISTS visitor_limits(
      fingerprint TEXT PRIMARY KEY, expires REAL);
    CREATE TABLE IF NOT EXISTS closure_payouts(
      id TEXT PRIMARY KEY, user_id TEXT REFERENCES users(id), amount INTEGER NOT NULL CHECK(amount>0),
      phone TEXT NOT NULL, status TEXT NOT NULL, receipt TEXT UNIQUE, created TEXT);
    CREATE UNIQUE INDEX IF NOT EXISTS one_pending_closure_payout ON closure_payouts(user_id) WHERE status='requested';
    CREATE TABLE IF NOT EXISTS refunds(
      tip_id TEXT PRIMARY KEY REFERENCES tips(id), status TEXT, receipt TEXT UNIQUE,
      reason TEXT, created TEXT);
    CREATE TABLE IF NOT EXISTS provider_jobs(
      withdrawal_id TEXT PRIMARY KEY REFERENCES withdrawals(id), state TEXT,
      conversation TEXT UNIQUE, originator TEXT UNIQUE, callback_token TEXT UNIQUE,
      receipt TEXT UNIQUE, updated TEXT);
    CREATE TABLE IF NOT EXISTS callback_inbox(
      checkout TEXT PRIMARY KEY, payload TEXT NOT NULL, created REAL, checked REAL DEFAULT 0);
    CREATE TABLE IF NOT EXISTS payout_callback_inbox(
      withdrawal_id TEXT PRIMARY KEY REFERENCES withdrawals(id), payload TEXT NOT NULL,
      created REAL NOT NULL, checked REAL NOT NULL DEFAULT 0);
    CREATE TABLE IF NOT EXISTS reconciliation(
      tip_id TEXT PRIMARY KEY REFERENCES tips(id), checked REAL, result TEXT);
    CREATE TABLE IF NOT EXISTS assets(
      id TEXT PRIMARY KEY, user_id TEXT REFERENCES users(id), data BLOB, created TEXT);
    """)

def state(db, uid):
    db.execute("INSERT OR IGNORE INTO account_state(user_id) VALUES(?)", (uid,))
    return db.execute("SELECT * FROM account_state WHERE user_id=?", (uid,)).fetchone()

def private_state(db, user):
    import admin
    row = state(db, user["id"])
    return dict(role=admin.role(db,user["id"]), accountState=row["state"], emailVerified=row["email_verified"] == user["email"],
                phoneVerified=row["phone_verified"] == user["phone"])

def audit(s, db, event, reference, detail=""):
    db.execute("INSERT INTO audit(event,reference,detail,created) VALUES(?,?,?,?)",
               (event, reference, detail[:500], s.stamp()))

def enqueue(s, db, key, uid, channel, destination, subject, body):
    db.execute("""INSERT OR IGNORE INTO outbox
      (id,user_id,channel,destination,subject,body,created) VALUES(?,?,?,?,?,?,?)""",
      (key, uid, channel, destination, subject, body, s.stamp()))

def notifications(s, db):
    for row in db.execute("""SELECT tips.*,users.email,users.profile FROM tips JOIN users
      ON users.id=tips.creator_id WHERE tips.status='paid' AND NOT EXISTS
      (SELECT 1 FROM outbox WHERE outbox.id='tip:'||tips.id)""").fetchall():
        profile = json.loads(row["profile"])
        if profile.get("notifications", {}).get("support", True):
            enqueue(s, db, "tip:"+row["id"], row["creator_id"], "email", row["email"],
                    "New support received", f"Payment confirmed: KES {row['amount']}. Fee: KES {row['fee']}. Reference: {row['id']}. View your dashboard: {s.ORIGIN}/dashboard")
        else:
            enqueue(s, db, "tip:"+row["id"], row["creator_id"], "skip", "", "", "")
    for row in db.execute("""SELECT w.*,u.email,u.profile FROM withdrawals w JOIN users u
      ON u.id=w.user_id WHERE NOT EXISTS
      (SELECT 1 FROM outbox WHERE outbox.id='withdrawal:'||w.id||':'||w.status)""").fetchall():
        key = "withdrawal:"+row["id"]+":"+row["status"]
        if json.loads(row["profile"]).get("notifications", {}).get("withdrawals", True):
            enqueue(s, db, key, row["user_id"], "email", row["email"], "Withdrawal update",
                    f"Your KES {row['amount']} withdrawal is {row['status']}. Reference: {row['id']}. Receipt: {row['receipt'] or 'Not yet confirmed'}.")
        else:
            enqueue(s, db, key, row["user_id"], "skip", "", "", "")

def metrics(s, db, uid):
    views = db.execute("SELECT COALESCE(SUM(views),0) FROM daily_views WHERE user_id=?", (uid,)).fetchone()[0]
    paid = db.execute("SELECT COUNT(*) FROM tips WHERE creator_id=? AND status='paid'", (uid,)).fetchone()[0]
    initiated = db.execute("SELECT COUNT(*) FROM tips WHERE creator_id=?", (uid,)).fetchone()[0]
    pending = db.execute("SELECT COALESCE(SUM(amount),0) FROM tips WHERE creator_id=? AND status IN ('pending','review')", (uid,)).fetchone()[0]
    reserved = db.execute("SELECT COALESCE(SUM(amount),0) FROM withdrawals WHERE user_id=? AND status='requested'", (uid,)).fetchone()[0]
    series = [dict(row) for row in db.execute("""SELECT substr(created,1,10) day, SUM(amount-fee) earnings,
      COUNT(*) contributions FROM tips WHERE creator_id=? AND status='paid'
      AND id NOT IN (SELECT tip_id FROM refunds WHERE status IN ('requested','paid'))
      GROUP BY substr(created,1,10) ORDER BY day DESC LIMIT 30""", (uid,))]
    return dict(views=views, initiated=initiated, confirmed=paid,
                checkoutConversion=round(paid*100/initiated, 1) if initiated else 0,
                pending=pending, reserved=reserved, days=series)

def route(s, handler, db, path):
    body, method = handler.body, handler.command
    uid = None
    if path.startswith("/api/me/"):
        user = handler.session(db)
        uid = user["id"]
    if method == "GET" and path == "/api/public-info":
        return dict(supportEmail=os.getenv("SUPPORT_EMAIL", ""), operatorName=os.getenv("OPERATOR_NAME", ""),
                    policyStatus=os.getenv("POLICY_STATUS", "draft"),
                    payoutTiming=os.getenv("PAYOUT_TIMING", "Payout timing will be published before launch."),
                    automaticPayouts=os.getenv("AUTO_PAYOUTS") == "1",
                    emailEnabled=bool(os.getenv("SMTP_HOST")) or s.MODE == "simulation",
                    smsEnabled=bool(os.getenv("TWILIO_ACCOUNT_SID") and os.getenv("TWILIO_AUTH_TOKEN") and os.getenv("TWILIO_FROM")) or s.MODE == "simulation"), 200, None
    if method == "GET" and path == "/api/me/insights":
        return {"insights": metrics(s, db, uid)}, 200, None
    if method == "GET" and path == "/api/me/verification":
        return private_state(db, user), 200, None
    if method == "POST" and path == "/api/me/verification/request":
        handler.limit(db, "verify-send:"+uid, 3)
        kind = body.get("kind")
        s.require(kind in ("email", "phone"), "Choose email or phone.")
        s.require(s.password_ok(str(body.get("password", "")), user["password"]), "Enter your current password.", 403)
        s.require((bool(os.getenv("SMTP_HOST")) if kind == "email" else bool(os.getenv("TWILIO_ACCOUNT_SID") and os.getenv("TWILIO_AUTH_TOKEN") and os.getenv("TWILIO_FROM"))) or s.MODE == "simulation",
                  "Verification delivery is not configured yet.", 503)
        token = secrets.token_urlsafe(32) if kind == "email" else f"{secrets.randbelow(1000000):06d}"
        destination = user["email" if kind == "email" else "phone"]
        hashed = s.digest(uid+":"+kind+":"+token)
        db.execute("INSERT OR REPLACE INTO verification VALUES(?,?,?,?,?,0)", (uid,kind,destination,hashed,time.time()+600))
        message = ("Verify your email within 10 minutes: "+s.ORIGIN+"/verify-email#"+token if kind == "email" else "Your Fanya254 verification code: "+token+". Expires in 10 minutes. Do not share it.")
        enqueue(s, db, "verify:"+secrets.token_hex(16), uid, "email" if kind == "email" else "sms",
                destination, "Verify your Fanya254 account", message)
        return {"message": "Verification queued. Check your inbox or phone."}, 200, None
    if method == "POST" and path == "/api/me/verification/confirm":
        handler.limit(db, "verify-use:"+uid, 10)
        kind = body.get("kind")
        s.require(kind in ("email", "phone"), "Choose email or phone.")
        row = db.execute("SELECT * FROM verification WHERE user_id=? AND kind=?", (uid,kind)).fetchone()
        current = user["email" if kind == "email" else "phone"]
        s.require(row and row["expires"] > time.time() and row["attempts"] < 5 and row["destination"] == current,
                  "Verification expired. Request a new code.")
        db.execute("UPDATE verification SET attempts=attempts+1 WHERE user_id=? AND kind=?", (uid,kind))
        if not secrets.compare_digest(row["token"],s.digest(uid+":"+kind+":"+s.text(body,"token",200))):
            return {"error":"Invalid verification code."},400,None
        column = "email_verified" if kind == "email" else "phone_verified"
        state(db, uid)
        db.execute(f"UPDATE account_state SET {column}=? WHERE user_id=?", (current,uid))
        db.execute("DELETE FROM verification WHERE user_id=? AND kind=?", (uid,kind))
        audit(s, db, "verification:"+kind, uid)
        return private_state(db, user), 200, None
    if method == "POST" and path == "/api/me/avatar":
        handler.limit(db, "avatar:"+uid, 5)
        try:
            from PIL import Image, ImageOps
        except ImportError:
            raise s.Problem(503, "Photo uploads need the server image dependency installed.")
        try:
            data = base64.b64decode(s.text(body,"data",1500000), validate=True)
            s.require(len(data) <= 1000000, "Choose an image smaller than 1 MB.")
            with Image.open(io.BytesIO(data)) as image:
                s.require(image.format in ("JPEG","PNG","WEBP") and image.width*image.height <= 16000000, "Use a JPEG, PNG or WebP photo up to 16 megapixels.")
                image = ImageOps.exif_transpose(image)
                image = ImageOps.fit(image.convert("RGB"), (512,512))
                output = io.BytesIO()
                image.save(output, format="JPEG", quality=85)
        except s.Problem:
            raise
        except Exception:
            raise s.Problem(400, "That image could not be read. Choose another photo.")
        asset = secrets.token_hex(16)
        db.execute("INSERT INTO assets VALUES(?,?,?,?)", (asset,uid,output.getvalue(),s.stamp()))
        profile = json.loads(user["profile"])
        profile["avatar"] = "/api/assets/"+asset
        db.execute("UPDATE users SET profile=? WHERE id=?", (json.dumps(profile),uid))
        db.execute("DELETE FROM assets WHERE user_id=? AND id<>?", (uid,asset))
        return {"avatar":profile["avatar"]}, 201, None
    match = re.fullmatch(r"/api/creators/([a-z0-9_]+)/view", path)
    if method == "POST" and match:
        handler.limit(db, "view", 60)
        creator = db.execute("SELECT * FROM users WHERE username=?", (match[1],)).fetchone()
        s.require(creator and state(db,creator["id"])["state"] == "active", "Creator not found.",404)
        # Aggregate daily visits. Dedupe network/agent for one hour; never store raw IPs.
        now = time.time()
        day = datetime.now(timezone.utc).date().isoformat()
        fingerprint = s.digest(day+":"+creator["id"]+":"+handler.request_ip()+":"+handler.headers.get("User-Agent","")[:200])
        db.execute("DELETE FROM visitor_limits WHERE expires<?",(now,))
        if not db.execute("SELECT 1 FROM visitor_limits WHERE fingerprint=?",(fingerprint,)).fetchone():
            db.execute("INSERT INTO visitor_limits VALUES(?,?)",(fingerprint,now+3600))
            db.execute("""INSERT INTO daily_views VALUES(?,?,1)
              ON CONFLICT(user_id,day) DO UPDATE SET views=views+1""",(creator["id"],day))
        return {"ok":True},200,None
    if path == "/api/me/support":
        if method == "GET":
            return {"cases":[dict(row) for row in db.execute("SELECT * FROM support_cases WHERE user_id=? ORDER BY created DESC",(uid,))]},200,None
        if method == "POST":
            handler.limit(db, "support:"+uid, 5)
            category = body.get("category")
            s.require(category in ("payment","withdrawal","account","report","other"), "Choose a support topic.")
            message = s.text(body,"message",4000)
            s.require(len(message)>=10, "Please describe the issue in at least 10 characters.")
            reference = s.text(body,"reference",100)
            cid = secrets.token_hex(12)
            db.execute("""INSERT INTO support_cases(id,user_id,email,category,reference,message,created,updated)
              VALUES(?,?,?,?,?,?,?,?)""",(cid,uid,user["email"],category,reference,message,s.stamp(),s.stamp()))
            audit(s,db,"support:opened",cid)
            return {"id":cid,"message":"Request received. Keep this reference to track replies."},201,None
    if method == "POST" and path == "/api/support":
        handler.limit(db,"guest-support",3)
        email = s.text(body,"email",254).lower()
        s.require(re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",email),"Enter a valid email.")
        message = s.text(body,"message",4000)
        s.require(len(message)>=10,"Describe the issue in at least 10 characters.")
        cid = secrets.token_hex(12)
        db.execute("""INSERT INTO support_cases(id,email,category,reference,message,created,updated)
          VALUES(?,?,?,?,?,?,?)""",(cid,email,"payment",s.text(body,"reference",100),message,s.stamp(),s.stamp()))
        return {"id":cid,"message":"Support request received. Keep your reference."},201,None
    if path == "/api/me/closure-payout":
        if method == "GET":
            return {"payouts":[dict(row) for row in db.execute("SELECT * FROM closure_payouts WHERE user_id=? ORDER BY created DESC",(uid,))]},200,None
        if method == "POST":
            handler.limit(db,"closure-payout:"+uid,5)
            s.require(state(db,uid)["state"]=="closing","Request account closure first.")
            s.require(s.password_ok(str(body.get("password","")),user["password"]),"Enter your current password.",403)
            if s.MODE.startswith("daraja"):
                verified=private_state(db,user)
                s.require(verified["emailVerified"] and verified["phoneVerified"],"Verify email and payout phone first.",403)
            s.require(s.MODE!="disabled","Payouts are not configured.",503)
            existing=db.execute("SELECT * FROM closure_payouts WHERE user_id=? AND status='requested'",(uid,)).fetchone()
            if existing:
                return {"payout":dict(existing)},200,None
            amount=s.stats(db,uid)["balance"]
            s.require(amount>0,"No available balance remains.")
            cid=secrets.token_hex(16)
            db.execute("INSERT INTO closure_payouts VALUES(?,?,?,?, 'requested',NULL,?)",(cid,uid,amount,user["phone"],s.stamp()))
            audit(s,db,"closure:payout-reserved",cid)
            return {"payout":dict(db.execute("SELECT * FROM closure_payouts WHERE id=?",(cid,)).fetchone())},201,None
    if method == "POST" and path == "/api/me/close":
        s.require(s.password_ok(str(body.get("password","")),user["password"]),"Enter your current password.",403)
        s.require(body.get("confirmation") == "CLOSE", "Type CLOSE to request account closure.")
        s.require(state(db,uid)["state"] in ("active","closing"),"Contact support to resolve the account review before closure.",403)
        db.execute("UPDATE account_state SET state='closing' WHERE user_id=?",(uid,))
        audit(s,db,"account:closure-requested",uid)
        return {"message":"Closure requested. Your public page is hidden. Withdraw remaining funds and contact support to complete closure."},200,None
    return None

def callback(s, db, path, body):
    match = re.fullmatch(r"/api/mpesa/payout/(result|timeout)/([a-f0-9]{64})",path)
    if not match:
        return None
    s.require(s.MODE.startswith("daraja"),"Not found.",404)
    job = db.execute("SELECT * FROM provider_jobs WHERE callback_token=?",(s.digest(match[2]),)).fetchone()
    s.require(job,"Not found.",404)
    if job["state"] in ("paid","failed"):
        return {"ResultCode":0,"ResultDesc":"Already processed"},200,None
    if match[1] == "timeout":
        db.execute("UPDATE provider_jobs SET state='review',updated=? WHERE withdrawal_id=?",(s.stamp(),job["withdrawal_id"]))
        audit(s,db,"payout:timeout",job["withdrawal_id"])
        return {"ResultCode":0,"ResultDesc":"Reserved for review"},200,None
    result = body.get("Result",{})
    s.require(isinstance(result,dict) and result.get("ConversationID")
              and result.get("OriginatorConversationID"),"Invalid payout result.")
    db.execute("""INSERT INTO payout_callback_inbox(withdrawal_id,payload,created)
      VALUES(?,?,?) ON CONFLICT(withdrawal_id) DO UPDATE SET payload=excluded.payload""",
      (job["withdrawal_id"],json.dumps(body),time.time()))
    db.commit()
    db.execute("BEGIN IMMEDIATE")
    job = db.execute("SELECT * FROM provider_jobs WHERE withdrawal_id=?", (job["withdrawal_id"],)).fetchone()
    if not job["conversation"] or not job["originator"]:
        return {"ResultCode":0,"ResultDesc":"Stored pending correlation"},200,None
    return process_payout_result(s,db,job,body)


def process_payout_result(s, db, job, body):
    if job["state"] in ("paid","failed"):
        db.execute("DELETE FROM payout_callback_inbox WHERE withdrawal_id=?",(job["withdrawal_id"],))
        return {"ResultCode":0,"ResultDesc":"Already processed"},200,None
    result = body.get("Result",{})
    s.require(job["conversation"] and result.get("ConversationID") == job["conversation"]
              and result.get("OriginatorConversationID") == job["originator"],
              "Payout correlation is awaiting verification.",503)
    row = db.execute("SELECT * FROM withdrawals WHERE id=?",(job["withdrawal_id"],)).fetchone()
    s.require(row and row["status"] == "requested","Payout is already settled.",409)
    if str(result.get("ResultCode")) == "0":
        values = {v["Key"]:v.get("Value") for v in result.get("ResultParameters",{}).get("ResultParameter",[])}
        receiver = str(values.get("ReceiverPartyPublicName","")).split(" - ")[0].strip()
        s.require(str(values.get("TransactionAmount")) in (str(row["amount"]),str(float(row["amount"])))
                  and s.phone(receiver) == row["phone"] and result.get("TransactionID"),"Payout details do not match.",409)
        receipt = str(result["TransactionID"])
        db.execute("UPDATE withdrawals SET status='paid',receipt=? WHERE id=?",(receipt,row["id"]))
        db.execute("UPDATE provider_jobs SET state='paid',receipt=?,updated=? WHERE withdrawal_id=?",(receipt,s.stamp(),row["id"]))
    else:
        # Preserve funds until an operator independently verifies a failed disbursement.
        db.execute("UPDATE provider_jobs SET state='review',updated=? WHERE withdrawal_id=?",(s.stamp(),row["id"]))
    db.execute("DELETE FROM payout_callback_inbox WHERE withdrawal_id=?",(row["id"],))
    audit(s,db,"payout:callback",row["id"],str(result.get("ResultCode")))
    return {"ResultCode":0,"ResultDesc":"Accepted"},200,None
