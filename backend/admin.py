"""Platform administration. Roles are granted only through the operator CLI."""
import json
import re


def role(db, user_id):
    row = db.execute("SELECT role FROM account_roles WHERE user_id=?", (user_id,)).fetchone()
    return row["role"] if row else "creator"


def set_role(s, db, user, value):
    s.require(value in ("admin", "creator"), "Choose admin or creator.")
    s.require(s.features.state(db, user["id"])["state"] == "active", "Only active accounts can change role.")
    old = role(db, user["id"])
    db.execute("INSERT INTO account_roles(user_id,role) VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET role=excluded.role",
               (user["id"], value))
    if old != value:
        db.execute("DELETE FROM sessions WHERE user_id=?", (user["id"],))
        s.features.audit(s, db, "account:role-changed", user["id"], old + " -> " + value)


def route(s, handler, db, path):
    if not path.startswith("/api/admin/"):
        return None
    actor = handler.session(db)
    s.require(role(db, actor["id"]) == "admin" and s.features.state(db, actor["id"])["state"] == "active",
              "Administrator access is required.", 403)
    if handler.command == "GET" and path == "/api/admin/overview":
        summary = {
            "creators": db.execute("""SELECT COUNT(*) FROM users u LEFT JOIN account_roles r ON r.user_id=u.id
              JOIN account_state a ON a.user_id=u.id WHERE COALESCE(r.role,'creator')='creator' AND a.state!='closed'""").fetchone()[0],
            "confirmedSupport": db.execute("""SELECT COALESCE(SUM(amount),0) FROM tips
              WHERE status='paid' AND id NOT IN(SELECT tip_id FROM refunds WHERE status IN('requested','paid'))""").fetchone()[0],
            "platformFees": db.execute("""SELECT COALESCE(SUM(fee),0) FROM tips
              WHERE status='paid' AND id NOT IN(SELECT tip_id FROM refunds WHERE status IN('requested','paid'))""").fetchone()[0],
            "pendingPayouts": db.execute("SELECT COUNT(*) FROM withdrawals WHERE status='requested'").fetchone()[0],
            "openCases": db.execute("SELECT COUNT(*) FROM support_cases WHERE status='open'").fetchone()[0],
        }
        users = []
        for row in db.execute("""SELECT u.id,u.username,u.email,u.profile,u.created,a.state,
              COALESCE(r.role,'creator') role FROM users u JOIN account_state a ON a.user_id=u.id
              LEFT JOIN account_roles r ON r.user_id=u.id ORDER BY u.created DESC LIMIT 100"""):
            value = dict(row)
            value["displayName"] = json.loads(value.pop("profile")).get("displayName", value["username"])
            users.append(value)
        tips = [dict(row) for row in db.execute("""SELECT t.id,u.username,t.amount,t.fee,t.status,t.receipt,t.created
              FROM tips t JOIN users u ON u.id=t.creator_id ORDER BY t.created DESC LIMIT 100""")]
        payouts = [dict(row) for row in db.execute("""SELECT w.id,u.username,w.amount,w.status,w.receipt,w.created,
              substr(w.phone,-4) phoneEnding FROM withdrawals w JOIN users u ON u.id=w.user_id
              ORDER BY w.created DESC LIMIT 100""")]
        cases = [dict(row) for row in db.execute("""SELECT c.id,u.username,c.email,c.category,c.reference,c.message,
              c.status,c.reply,c.created FROM support_cases c LEFT JOIN users u ON u.id=c.user_id
              ORDER BY c.created DESC LIMIT 100""")]
        events = [dict(row) for row in db.execute("SELECT event,reference,created FROM audit ORDER BY id DESC LIMIT 25")]
        return {"summary":summary,"users":users,"tips":tips,"payouts":payouts,"cases":cases,
                "events":events,"paymentMode":s.MODE}, 200, None

    if handler.command == "POST":
        handler.limit(db,"admin-action:"+actor["id"],10)
        body = handler.body
        s.require(s.password_ok(str(body.get("password","")),actor["password"]), "Enter your current admin password.",403)
        match = re.fullmatch(r"/api/admin/users/([a-f0-9]+)/state", path)
        if match:
            user = db.execute("SELECT * FROM users WHERE id=?",(match[1],)).fetchone()
            s.require(user,"Account not found.",404)
            s.require(user["id"] != actor["id"] and role(db,user["id"]) != "admin",
                      "Admin accounts cannot be restricted here.",403)
            target = body.get("state")
            reason = s.text(body,"reason",500)
            s.require(target in ("active","restricted") and len(reason)>=5,"Choose a state and provide a reason.")
            s.require(s.features.state(db,user["id"])["state"] in ("active","restricted"),
                      "Closing or closed accounts cannot be changed here.",409)
            db.execute("UPDATE account_state SET state=? WHERE user_id=?",(target,user["id"]))
            s.features.audit(s,db,"admin:account-"+target,user["id"],"By "+actor["username"]+": "+reason)
            return {"ok":True},200,None
        match = re.fullmatch(r"/api/admin/support/([a-f0-9]+)/reply",path)
        if match:
            case = db.execute("SELECT * FROM support_cases WHERE id=?",(match[1],)).fetchone()
            s.require(case,"Support request not found.",404)
            message = s.text(body,"message",4000)
            s.require(len(message)>=2,"Write a reply.")
            status = "closed" if body.get("close") is True else "open"
            db.execute("UPDATE support_cases SET reply=?,status=?,updated=? WHERE id=?",
                       (message,status,s.stamp(),case["id"]))
            s.features.enqueue(s,db,"support-reply:"+s.secrets.token_hex(16),case["user_id"],"email",case["email"],
                               "Support request update",message+"\nReference: "+case["id"])
            s.features.audit(s,db,"admin:support-replied",case["id"],"By "+actor["username"])
            return {"ok":True},200,None
    raise s.Problem(404,"Admin route not found.")
