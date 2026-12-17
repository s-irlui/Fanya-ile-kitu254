"""Check launch configuration without printing secrets, sending money or changing settings."""
import argparse
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
python = ROOT / ".venv/bin/python"
if __name__ == "__main__" and python.is_file() and Path(sys.prefix).resolve() != python.parent.parent.resolve():
    os.execv(str(python), [str(python), str(Path(__file__).resolve()), *sys.argv[1:]])


def configured(env, key):
    value = str(env.get(key) or "").strip()
    return bool(value) and "*" not in value and "your-domain.example" not in value


def public_https(value, stable=False):
    try:
        parsed = urlsplit(value or "")
        hostname = parsed.hostname or ""
        return bool(parsed.scheme == "https" and hostname and not parsed.username and not parsed.password
                    and not parsed.query and not parsed.fragment and hostname not in ("localhost","127.0.0.1")
                    and not hostname.endswith(".example")
                    and (not stable or not hostname.endswith(".trycloudflare.com")))
    except ValueError:
        return False


def report(env, target="live"):
    groups = {
        "collection": ("MPESA_CONSUMER_KEY", "MPESA_CONSUMER_SECRET", "MPESA_SHORTCODE", "MPESA_PASSKEY", "MPESA_CALLBACK_SECRET"),
    }
    if target == "live":
        groups.update(
            automaticPayouts=("MPESA_B2C_INITIATOR","MPESA_B2C_SECURITY_CREDENTIAL","MPESA_B2C_SHORTCODE"),
            emailDelivery=("SMTP_HOST","SMTP_FROM"),
            phoneVerification=("TWILIO_ACCOUNT_SID","TWILIO_AUTH_TOKEN","TWILIO_FROM"),
            operatorIdentity=("OPERATOR_NAME","SUPPORT_EMAIL","APP_DOMAIN"),
        )
    checks = {group: all(configured(env,key) for key in keys) for group,keys in groups.items()}
    missing = [key for keys in groups.values() for key in keys if not configured(env,key)]
    checks["callbackUrl"] = public_https(env.get("MPESA_CALLBACK_URL"), stable=target=="live")
    checks["callbackSecret"] = len(str(env.get("MPESA_CALLBACK_SECRET") or "")) >= 32
    expected = "daraja-live" if target=="live" else "daraja-sandbox"
    checks["paymentMode"] = env.get("PAYMENT_MODE") == expected
    if target=="live":
        checks["publicOrigin"] = public_https(env.get("APP_ORIGIN"),stable=True) and not urlsplit(env.get("APP_ORIGIN","")).path
        checks["matchingDomain"] = bool(env.get("APP_DOMAIN")) and urlsplit(env.get("APP_ORIGIN","")).hostname == env.get("APP_DOMAIN")
        checks["automaticPayoutsEnabled"] = env.get("AUTO_PAYOUTS") == "1"
        checks["payoutCallbackUrl"] = public_https(env.get("MPESA_PAYOUT_CALLBACK_URL"),stable=True)
        checks["policiesReviewed"] = env.get("POLICY_STATUS") == "approved"
    return {
        "target": target, "configurationComplete": all(checks.values()), "checks": checks,
        "missingSettings": missing,
        "providerAcceptance": "Not established by configuration checks. Complete payment, payout and delivery acceptance tests.",
        "paymentsInitiated": False,
    }


def main():
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env", override=False)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=("sandbox","live"), default="live")
    args = parser.parse_args()
    result = report(os.environ, args.target)
    print(json.dumps(result,indent=2))
    return 0 if result["configurationComplete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
