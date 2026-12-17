"""Operator-only commands; never exposed over HTTP."""
import argparse
import json
import server

def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list-withdrawals")
    settle = sub.add_parser("settle-withdrawal")
    settle.add_argument("id")
    settle.add_argument("--status", choices=["paid", "failed"], required=True)
    settle.add_argument("--receipt")
    args = parser.parse_args()
    server.init_db()
    with server.database() as db:
        if args.command == "list-withdrawals":
            for row in db.execute("SELECT * FROM withdrawals WHERE status='requested' ORDER BY created"):
                print(json.dumps(dict(row)))
            return
        row = db.execute("SELECT * FROM withdrawals WHERE id=?", (args.id,)).fetchone()
        if not row:
            parser.error("Withdrawal does not exist.")
        if args.status == "paid" and not args.receipt:
            parser.error("A verified provider payout receipt is required.")
        if row["status"] != "requested":
            if row["status"] == args.status and row["receipt"] == args.receipt:
                print("Already settled.")
                return
            parser.error("Withdrawal is already final. Investigate instead of changing its outcome.")
        job = db.execute("SELECT * FROM provider_jobs WHERE withdrawal_id=?",(args.id,)).fetchone()
        if job and job["state"] == "submitting":
            parser.error("Payout submission may still be running. Investigate before settlement.")
        db.execute("UPDATE provider_jobs SET state=?,receipt=?,updated=? WHERE withdrawal_id=?",
                   (args.status,args.receipt if args.status=="paid" else None,server.stamp(),args.id))
        db.execute("UPDATE withdrawals SET status=?,receipt=? WHERE id=?",
                   (args.status,args.receipt if args.status=="paid" else None,args.id))
        server.features.audit(server,db,"payout:operator-settled",args.id,args.status)
        server.features.notifications(server,db)
    print("Withdrawal settlement recorded. This command does not send money.")

if __name__ == "__main__":
    main()
