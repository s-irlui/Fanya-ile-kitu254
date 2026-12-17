"""Operator commands. These commands record evidence; only send-payouts sends money."""
import argparse
import json
import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path
import features
import server as s

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    sub.add_parser("status")
    assign=sub.add_parser("set-role"); assign.add_argument("username"); assign.add_argument("--role",choices=["admin","creator"],required=True)
    sub.add_parser("reconcile")
    sub.add_parser("send-payouts")
    sub.add_parser("send-notifications")
    sub.add_parser("list-cases")
    sub.add_parser("list-closure-payouts")
    closure=sub.add_parser("settle-closure-payout"); closure.add_argument("id"); closure.add_argument("--status",choices=["paid","failed"],required=True); closure.add_argument("--receipt")
    sub.add_parser("list-review")
    restrict=sub.add_parser("restrict-account"); restrict.add_argument("username"); restrict.add_argument("--reason",required=True)
    restore=sub.add_parser("restore-account"); restore.add_argument("username"); restore.add_argument("--reason",required=True)
    backup=sub.add_parser("backup"); backup.add_argument("destination")
    reply=sub.add_parser("reply-case"); reply.add_argument("id"); reply.add_argument("--message",required=True); reply.add_argument("--close",action="store_true")
    close=sub.add_parser("close-account"); close.add_argument("username"); close.add_argument("--reason",required=True)
    refund=sub.add_parser("request-refund"); refund.add_argument("id"); refund.add_argument("--reason",required=True)
    settle=sub.add_parser("settle-refund"); settle.add_argument("id"); settle.add_argument("--receipt",required=True)
    recover=sub.add_parser("recover-payment"); recover.add_argument("id"); recover.add_argument("--receipt",required=True); recover.add_argument("--amount",type=int,required=True); recover.add_argument("--phone",required=True); recover.add_argument("--verified-provider-record",action="store_true",required=True)
    args=parser.parse_args()
    s.init_db()
    if args.command in ("reconcile","send-payouts","send-notifications"):
        import worker
        action={"reconcile":worker.reconcile,"send-payouts":worker.payouts,"send-notifications":worker.send_notifications}[args.command]
        print(action()); return
    if args.command=="backup":
        target=Path(args.destination).resolve()
        s.require(target != s.DB_PATH.resolve() and not target.exists(),"Choose a new backup file.")
        target.parent.mkdir(parents=True,exist_ok=True)
        with closing(sqlite3.connect(s.DB_PATH)) as source, closing(sqlite3.connect(target)) as destination:
            source.backup(destination)
        target.chmod(0o600)
        print("Consistent SQLite backup saved."); return
    with s.database() as db:
        if args.command=="set-role":
            import admin
            user=db.execute("SELECT * FROM users WHERE username=?",(args.username.lstrip("@").lower(),)).fetchone()
            s.require(user,"Account not found.")
            admin.set_role(s,db,user,args.role)
            print("Role updated to "+args.role+". Sign in again; role changes revoke existing sessions.")
            return
        if args.command=="status":
            queries={"unmatchedCallbacks":"SELECT COUNT(*) FROM callback_inbox",
              "unmatchedPayoutCallbacks":"SELECT COUNT(*) FROM payout_callback_inbox",
              "pendingClosurePayouts":"SELECT COUNT(*) FROM closure_payouts WHERE status='requested'",
              "pendingPayments":"SELECT COUNT(*) FROM tips WHERE status IN ('pending','review')",
              "pendingWithdrawals":"SELECT COUNT(*) FROM withdrawals WHERE status='requested'",
              "payoutsNeedingReview":"SELECT COUNT(*) FROM provider_jobs WHERE state IN ('submitting','review')",
              "queuedNotifications":"SELECT COUNT(*) FROM outbox WHERE status IN ('queued','sending')",
              "failedNotifications":"SELECT COUNT(*) FROM outbox WHERE status='failed'",
              "openCases":"SELECT COUNT(*) FROM support_cases WHERE status='open'"}
            result={key:db.execute(query).fetchone()[0] for key,query in queries.items()}
            row=db.execute("SELECT value FROM metadata WHERE key='worker_heartbeat'").fetchone()
            backup_time=db.execute("SELECT value FROM metadata WHERE key='last_backup_at'").fetchone()
            result["lastBackupAt"]=float(backup_time[0]) if backup_time else None
            result.update(paymentMode=s.MODE,workerHeartbeat=row[0] if row else None,automaticPayouts=os.getenv("AUTO_PAYOUTS")=="1",
                          policyStatus=os.getenv("POLICY_STATUS","draft"))
            print(json.dumps(result,indent=2)); return
        if args.command=="list-closure-payouts":
            for row in db.execute("SELECT * FROM closure_payouts WHERE status='requested' ORDER BY created"):
                print(json.dumps(dict(row)))
            return
        if args.command=="list-cases":
            for row in db.execute("SELECT * FROM support_cases WHERE status='open' ORDER BY created"):
                print(json.dumps(dict(row)))
            return
        if args.command=="list-review":
            for row in db.execute("""SELECT id,amount,status,checkout,created FROM tips WHERE status IN ('pending','review')"""):
                print(json.dumps(dict(row)))
            for row in db.execute("SELECT withdrawal_id,state,conversation,updated FROM provider_jobs WHERE state IN ('submitting','submitted','review')"):
                print(json.dumps(dict(row)))
            return
        if args.command=="settle-closure-payout":
            row=db.execute("SELECT * FROM closure_payouts WHERE id=?",(args.id,)).fetchone()
            s.require(row,"Closure payout not found.")
            if row["status"]!="requested":
                s.require(row["status"]==args.status and row["receipt"]==args.receipt,"Closure payout already final.")
                print("Already settled."); return
            s.require(args.status!="paid" or args.receipt,"A verified provider receipt is required.")
            db.execute("UPDATE closure_payouts SET status=?,receipt=? WHERE id=?",(args.status,args.receipt if args.status=="paid" else None,args.id))
            features.audit(s,db,"closure:payout-settled",args.id,args.status)
            user=db.execute("SELECT * FROM users WHERE id=?",(row["user_id"],)).fetchone()
            features.enqueue(s,db,"closure:"+args.id+":"+args.status,row["user_id"],"email",user["email"],"Closure payout update",
                             f"Your remaining KES {row['amount']} payout is {args.status}. Reference: {args.id}. Receipt: {args.receipt or 'None'}.")
        elif args.command in ("restrict-account","restore-account"):
            user=db.execute("SELECT * FROM users WHERE username=?",(args.username,)).fetchone()
            s.require(user,"Account not found.")
            current=features.state(db,user["id"])["state"]
            s.require(current in ("active","restricted"),"Closed or closing accounts cannot be changed here.")
            new_state="restricted" if args.command=="restrict-account" else "active"
            db.execute("UPDATE account_state SET state=? WHERE user_id=?",(new_state,user["id"]))
            features.audit(s,db,"account:"+new_state,user["id"],args.reason)
            features.enqueue(s,db,"account:"+s.secrets.token_hex(16),user["id"],"email",user["email"],
                             "Account review update","Your account is "+new_state+". Reason: "+args.reason[:500]+". Contact support for human review.")
        elif args.command=="reply-case":
            row=db.execute("SELECT * FROM support_cases WHERE id=?",(args.id,)).fetchone()
            s.require(row,"Support case not found.")
            db.execute("UPDATE support_cases SET reply=?,status=?,updated=? WHERE id=?",
                       (args.message[:4000],"closed" if args.close else "open",s.stamp(),args.id))
            features.enqueue(s,db,"reply:"+s.secrets.token_hex(16),row["user_id"],"email",row["email"],
                             "Support update "+row["id"],args.message[:4000])
            features.audit(s,db,"support:reply",args.id)
        elif args.command=="close-account":
            user=db.execute("SELECT * FROM users WHERE username=?",(args.username,)).fetchone()
            s.require(user,"Account not found.")
            uid=user["id"]
            s.require(features.state(db,uid)["state"]=="closing","Creator must request closure first.")
            s.require(s.stats(db,uid)["balance"]==0,"Settle remaining funds before closing.")
            s.require(not db.execute("SELECT 1 FROM tips WHERE creator_id=? AND status IN ('pending','review')",(uid,)).fetchone()
                      and not db.execute("SELECT 1 FROM withdrawals WHERE user_id=? AND status='requested'",(uid,)).fetchone()
                      and not db.execute("SELECT 1 FROM closure_payouts WHERE user_id=? AND status='requested'",(uid,)).fetchone()
                      and not db.execute("SELECT 1 FROM refunds JOIN tips ON tips.id=refunds.tip_id WHERE creator_id=? AND refunds.status='requested'",(uid,)).fetchone(),
                      "Resolve pending transactions first.")
            db.execute("UPDATE account_state SET state='closed',closed_at=?,email_verified=NULL,phone_verified=NULL WHERE user_id=?",(s.stamp(),uid))
            db.execute("DELETE FROM sessions WHERE user_id=?",(uid,))
            db.execute("DELETE FROM resets WHERE user_id=?",(uid,))
            db.execute("DELETE FROM verification WHERE user_id=?",(uid,))
            db.execute("DELETE FROM assets WHERE user_id=?",(uid,))
            db.execute("UPDATE outbox SET status='cancelled',body='' WHERE user_id=? AND status IN ('queued','sending')",(uid,))
            db.execute("UPDATE users SET email=?,phone='',password=?,profile=? WHERE id=?",
                       (uid+"@closed.invalid",s.password_hash(s.secrets.token_urlsafe(32)),json.dumps({"displayName":"Closed account","bio":"","avatar":""}),uid))
            features.audit(s,db,"account:closed",uid,args.reason)
        elif args.command=="request-refund":
            row=db.execute("SELECT * FROM tips WHERE id=?",(args.id,)).fetchone()
            s.require(row and row["status"]=="paid","Only confirmed payments can be refunded.")
            if db.execute("SELECT 1 FROM refunds WHERE tip_id=?",(args.id,)).fetchone():
                print("Refund already exists. No additional money reserved."); return
            s.require(s.stats(db,row["creator_id"])["balance"] >= row["amount"]-row["fee"],"Insufficient creator funds. Resolve recovery before reserving refund.")
            db.execute("INSERT INTO refunds VALUES(?,'requested',NULL,?,?)",(args.id,args.reason[:500],s.stamp()))
            features.audit(s,db,"refund:reserved",args.id,args.reason)
            print("Refund reserved. Use the approved provider reversal channel, verify completion, then settle-refund. No money sent.")
        elif args.command=="settle-refund":
            row=db.execute("SELECT * FROM refunds WHERE tip_id=?",(args.id,)).fetchone()
            s.require(row,"Refund not found.")
            if row["status"]=="paid":
                s.require(row["receipt"]==args.receipt,"Refund already settled with another receipt.")
                print("Already settled."); return
            s.require(args.receipt.strip() and not args.receipt.startswith("SIM-"),"Provide the actual verified refund receipt.")
            db.execute("UPDATE refunds SET status='paid',receipt=? WHERE tip_id=?",(args.receipt,args.id))
            features.audit(s,db,"refund:settled",args.id,args.receipt)
        elif args.command=="recover-payment":
            row=db.execute("SELECT * FROM tips WHERE id=?",(args.id,)).fetchone()
            s.require(row and row["status"] in ("pending","review"),"Payment must need review.")
            s.require(args.amount==row["amount"] and s.phone(args.phone)==row["phone"],"Provider evidence does not match payment.")
            s.require(row["checkout"],"No checkout reference: investigate with provider; do not infer payment.")
            result=s.daraja("/mpesa/stkpushquery/v1/query",{**s.stk_fields(),"CheckoutRequestID":row["checkout"]})
            s.require(str(result.get("ResultCode"))=="0","Provider has not confirmed success.")
            s.require(args.receipt.strip() and not args.receipt.startswith("SIM-"),"Enter a real verified provider receipt.")
            db.execute("UPDATE tips SET status='paid',receipt=? WHERE id=?",(args.receipt,args.id))
            features.audit(s,db,"payment:recovered",args.id,args.receipt)
        features.notifications(s,db)
    print("Recorded.")

if __name__=="__main__":
    try:
        main()
    except s.Problem as error:
        raise SystemExit(error.message)
