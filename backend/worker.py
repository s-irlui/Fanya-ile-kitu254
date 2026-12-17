"""Run periodically or as a service. Claims commit BEFORE any external side effect."""
import argparse
import base64
import json
import os
import smtplib
import ssl
import time
from email.message import EmailMessage
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import server as s
import features
import backup

def deliver(row):
    if row["channel"] == "skip":
        return
    if s.MODE == "simulation":
        folder = s.DB_PATH.parent / "outbox"
        folder.mkdir(parents=True,exist_ok=True)
        folder.chmod(0o700)
        file = folder / (row["id"].replace(":","-")+".json")
        file.write_text(json.dumps({k:row[k] for k in ("channel","destination","subject","body")}),encoding="utf-8")
        file.chmod(0o600)
        return
    if row["channel"] == "email":
        if not os.getenv("SMTP_HOST") or not os.getenv("SMTP_FROM"):
            raise RuntimeError("smtp_not_configured")
        message = EmailMessage()
        message["From"] = os.environ["SMTP_FROM"]
        message["To"] = row["destination"]
        message["Subject"] = row["subject"]
        message["Message-ID"] = "<"+s.digest(row["id"])+"@fanya254.local>"
        message.set_content(row["body"])
        with smtplib.SMTP(os.environ["SMTP_HOST"],int(os.getenv("SMTP_PORT","587")),timeout=20) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            if os.getenv("SMTP_USER"):
                smtp.login(os.environ["SMTP_USER"],os.environ["SMTP_PASSWORD"])
            smtp.send_message(message)
    elif row["channel"] == "sms":
        sid, token, sender = (os.getenv(k,"") for k in ("TWILIO_ACCOUNT_SID","TWILIO_AUTH_TOKEN","TWILIO_FROM"))
        if not sid.startswith("AC") or len(sid) != 34 or not token or not sender:
            raise RuntimeError("sms_not_configured")
        auth = base64.b64encode((sid+":"+token).encode()).decode()
        payload = urlencode({"To":"+"+row["destination"],"From":sender,"Body":row["body"]}).encode()
        request = Request("https://api.twilio.com/2010-04-01/Accounts/"+sid+"/Messages.json",
                          data=payload,headers={"Authorization":"Basic "+auth,"Content-Type":"application/x-www-form-urlencoded"})
        with urlopen(request,timeout=20) as response:
            result = json.load(response)
            if not result.get("sid") or result.get("status") in ("failed","undelivered"):
                raise RuntimeError("sms_rejected")

def send_notifications(limit=20):
    sent=0
    for _ in range(limit):
        with s.database() as db:
            now=time.time()
            row=db.execute("""SELECT * FROM outbox WHERE (status='queued' OR (status='sending' AND lease_until<?))
              AND next_at<=? AND attempts<10 ORDER BY created LIMIT 1""",(now,now)).fetchone()
            if not row:
                break
            row=dict(row)
            db.execute("UPDATE outbox SET status='sending',attempts=attempts+1,lease_until=? WHERE id=?",(now+120,row["id"]))
        try:
            deliver(row)
        except Exception as error:
            with s.database() as db:
                attempts=row["attempts"]+1
                db.execute("UPDATE outbox SET status=?,next_at=?,lease_until=0 WHERE id=?",
                           ("failed" if attempts>=10 else "queued",time.time()+min(3600,30*2**attempts),row["id"]))
                features.audit(s,db,"notification:retry",row["id"],type(error).__name__)
        else:
            with s.database() as db:
                db.execute("UPDATE outbox SET status='sent',body='',lease_until=0 WHERE id=?",(row["id"],))
            sent+=1
    return sent

def reconcile(limit=10):
    if not s.MODE.startswith("daraja"):
        return 0
    with s.database() as db:
        rows=[dict(row) for row in db.execute("""SELECT t.* FROM tips t LEFT JOIN reconciliation r ON r.tip_id=t.id
          WHERE t.status IN ('pending','review') AND t.checkout IS NOT NULL
          AND COALESCE(r.checked,0)<? ORDER BY t.created LIMIT ?""",(time.time()-300,limit))]
    for row in rows:
        # Lease this query across workers. Never initiate a second STK charge here.
        with s.database() as db:
            previous=db.execute("SELECT checked FROM reconciliation WHERE tip_id=?",(row["id"],)).fetchone()
            if previous and previous[0]>time.time()-300:
                continue
            db.execute("INSERT OR REPLACE INTO reconciliation VALUES(?,?,'querying')",(row["id"],time.time()))
        try:
            result=s.daraja("/mpesa/stkpushquery/v1/query",{**s.stk_fields(),"CheckoutRequestID":row["checkout"]})
            code=str(result.get("ResultCode","unknown"))
            with s.database() as db:
                db.execute("UPDATE reconciliation SET result=? WHERE tip_id=?",(code,row["id"]))
                if code in ("1032","1","2001"):
                    db.execute("UPDATE tips SET status='failed' WHERE id=? AND status IN ('pending','review')",(row["id"],))
                elif code=="0":
                    # STK Query alone lacks receipt/amount/phone evidence. Await validated callback or operator evidence.
                    db.execute("UPDATE tips SET status='review' WHERE id=? AND status='pending'",(row["id"],))
                features.audit(s,db,"payment:queried",row["id"],code)
        except s.Problem:
            with s.database() as db:
                db.execute("UPDATE reconciliation SET result='provider_unavailable' WHERE tip_id=?",(row["id"],))
    return len(rows)

def payouts(limit=5):
    if not s.MODE.startswith("daraja") or os.getenv("AUTO_PAYOUTS")!="1":
        return 0
    required=("MPESA_B2C_INITIATOR","MPESA_B2C_SECURITY_CREDENTIAL","MPESA_B2C_SHORTCODE","MPESA_PAYOUT_CALLBACK_URL")
    if not all(os.getenv(k) for k in required) or not os.environ["MPESA_PAYOUT_CALLBACK_URL"].startswith("https://"):
        raise RuntimeError("Configure the B2C initiator, credential, shortcode and HTTPS callback base before enabling payouts.")
    submitted=0
    for _ in range(limit):
        raw_token=s.secrets.token_hex(32)
        with s.database() as db:
            row=db.execute("""SELECT w.* FROM withdrawals w JOIN users u ON u.id=w.user_id
              JOIN account_state a ON a.user_id=u.id WHERE w.status='requested'
              AND a.email_verified=u.email AND a.phone_verified=w.phone AND w.phone=u.phone
              AND a.state IN ('active','closing')
              AND NOT EXISTS(SELECT 1 FROM provider_jobs j WHERE j.withdrawal_id=w.id)
              ORDER BY w.created LIMIT 1""").fetchone()
            if not row:
                break
            row=dict(row)
            db.execute("""INSERT INTO provider_jobs(withdrawal_id,state,callback_token,updated)
              VALUES(?,'submitting',?,?)""",(row["id"],s.digest(raw_token),s.stamp()))
            features.audit(s,db,"payout:submitting",row["id"])
        base=os.environ["MPESA_PAYOUT_CALLBACK_URL"].rstrip("/")
        payload={"InitiatorName":os.environ["MPESA_B2C_INITIATOR"],
          "SecurityCredential":os.environ["MPESA_B2C_SECURITY_CREDENTIAL"],"CommandID":"BusinessPayment",
          "Amount":row["amount"],"PartyA":os.environ["MPESA_B2C_SHORTCODE"],"PartyB":row["phone"],
          "Remarks":"Creator withdrawal","Occasion":row["id"],
          "ResultURL":base+"/result/"+raw_token,"QueueTimeOutURL":base+"/timeout/"+raw_token}
        try:
            result=s.daraja("/mpesa/b2c/v1/paymentrequest",payload)
            s.require(str(result.get("ResponseCode"))=="0" and result.get("ConversationID")
                      and result.get("OriginatorConversationID"),"Payout response uncertain.",502)
            with s.database() as db:
                db.execute("""UPDATE provider_jobs SET state='submitted',conversation=?,originator=?,updated=?
                  WHERE withdrawal_id=? AND state='submitting'""",
                  (result["ConversationID"],result["OriginatorConversationID"],s.stamp(),row["id"]))
            submitted+=1
        except Exception as error:
            # Sending may already have happened. Keep reservation; never resubmit automatically.
            with s.database() as db:
                db.execute("UPDATE provider_jobs SET state='review',updated=? WHERE withdrawal_id=? AND state NOT IN ('paid','failed')",(s.stamp(),row["id"]))
                features.audit(s,db,"payout:review",row["id"],type(error).__name__)
    return submitted

def replay_callbacks(limit=10):
    if not s.MODE.startswith("daraja"):
        return 0
    with s.database() as db:
        rows=[dict(row) for row in db.execute("""SELECT c.* FROM callback_inbox c JOIN tips t
          ON t.checkout=c.checkout WHERE c.checked<? ORDER BY c.created LIMIT ?""",(time.time()-300,limit))]
    processed=0
    for row in rows:
        with s.database() as db:
            db.execute("UPDATE callback_inbox SET checked=? WHERE checkout=?",(time.time(),row["checkout"]))
            db.commit()
            db.execute("BEGIN IMMEDIATE")
            try:
                s.process_callback(db,json.loads(row["payload"]))
            except (s.Problem,ValueError,TypeError,KeyError):
                features.audit(s,db,"callback:review",s.digest(row["checkout"]))
            else:
                db.execute("DELETE FROM callback_inbox WHERE checkout=?",(row["checkout"],))
                features.notifications(s,db)
                processed+=1
    return processed



def replay_payout_callbacks(limit=10):
    if not s.MODE.startswith("daraja"):
        return 0
    with s.database() as db:
        rows=[dict(row) for row in db.execute("""SELECT c.* FROM payout_callback_inbox c
          JOIN provider_jobs j ON j.withdrawal_id=c.withdrawal_id
          WHERE j.conversation IS NOT NULL AND c.checked<? ORDER BY c.created LIMIT ?""",
          (time.time()-30,limit))]
    processed=0
    for row in rows:
        with s.database() as db:
            db.execute("UPDATE payout_callback_inbox SET checked=? WHERE withdrawal_id=?",
                       (time.time(),row["withdrawal_id"]))
            job=db.execute("SELECT * FROM provider_jobs WHERE withdrawal_id=?",(row["withdrawal_id"],)).fetchone()
            try:
                features.process_payout_result(s,db,job,json.loads(row["payload"]))
            except (s.Problem,ValueError,TypeError,KeyError):
                features.audit(s,db,"payout:callback-review",row["withdrawal_id"])
            else:
                features.notifications(s,db)
                processed+=1
    return processed


def tick():
    with s.database() as db:
        features.notifications(s,db)
        db.execute("DELETE FROM verification WHERE expires<?",(time.time(),))
        db.execute("DELETE FROM visitor_limits WHERE expires<?",(time.time(),))
        db.execute("""UPDATE provider_jobs SET state='review' WHERE state IN ('submitting','submitted')
          AND updated<strftime('%Y-%m-%dT%H:%M:%S','now','-1 day')""")
    backup.scheduled()
    result={"callbacksMatched":replay_callbacks(),"paymentsChecked":reconcile(),"payoutsSubmitted":payouts(),"payoutCallbacksMatched":replay_payout_callbacks(),"notificationsSent":send_notifications()}
    with s.database() as db:
        db.execute("INSERT OR REPLACE INTO metadata VALUES('worker_heartbeat',?)",(s.stamp(),))
    return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--once",action="store_true")
    parser.add_argument("--interval",type=int,default=30)
    args=parser.parse_args()
    s.init_db()
    while True:
        try:
            print(json.dumps(tick()),flush=True)
        except Exception as error:
            print(json.dumps({"event":"worker_error","type":type(error).__name__}),flush=True)
            if args.once:
                raise SystemExit(1)
        if args.once:
            break
        time.sleep(max(5,args.interval))

if __name__=="__main__":
    main()
