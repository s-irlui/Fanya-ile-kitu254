import importlib.util
import json
from pathlib import Path
import unittest
spec=importlib.util.spec_from_file_location("launch_readiness",Path(__file__).resolve().parents[1]/"scripts/check_launch.py")
checks=importlib.util.module_from_spec(spec)
spec.loader.exec_module(checks)

class LaunchConfigurationTests(unittest.TestCase):
    def test_report_never_prints_saved_secrets(self):
        env={key:"private-credential-never-print" for key in (
            "MPESA_CONSUMER_KEY","MPESA_CONSUMER_SECRET","MPESA_PASSKEY","MPESA_SHORTCODE","MPESA_CALLBACK_SECRET")}
        result=checks.report(env,"live")
        self.assertFalse(result["configurationComplete"])
        self.assertNotIn("private-credential-never-print",json.dumps(result))
        self.assertIn("MPESA_B2C_INITIATOR",result["missingSettings"])

    def test_temporary_callbacks_cannot_pass_live_configuration(self):
        self.assertTrue(checks.public_https("https://sandbox-test.trycloudflare.com/api/mpesa/callback"))
        self.assertFalse(checks.public_https("https://sandbox-test.trycloudflare.com/api/mpesa/callback",stable=True))
        for value in ("http://example.org/callback","https://username:password@example.org/callback",
                      "https://your-domain.example/callback","https://example.org/callback?secret=value"):
            self.assertFalse(checks.public_https(value))

    def test_complete_configuration_does_not_claim_provider_acceptance(self):
        env={key:"configured" for key in (
            "MPESA_CONSUMER_KEY","MPESA_CONSUMER_SECRET","MPESA_PASSKEY","MPESA_SHORTCODE",
            "MPESA_B2C_INITIATOR","MPESA_B2C_SECURITY_CREDENTIAL","MPESA_B2C_SHORTCODE",
            "SMTP_HOST","SMTP_FROM","TWILIO_ACCOUNT_SID","TWILIO_AUTH_TOKEN","TWILIO_FROM",
            "OPERATOR_NAME","SUPPORT_EMAIL")}
        env.update(MPESA_CALLBACK_SECRET="s"*40,MPESA_CALLBACK_URL="https://fanya.example.org/api/mpesa/callback",
                   MPESA_PAYOUT_CALLBACK_URL="https://fanya.example.org/api/mpesa/payout",
                   APP_ORIGIN="https://fanya.example.org",APP_DOMAIN="fanya.example.org",
                   PAYMENT_MODE="daraja-live",AUTO_PAYOUTS="1",POLICY_STATUS="approved")
        result=checks.report(env)
        self.assertTrue(result["configurationComplete"])
        self.assertIn("Not established",result["providerAcceptance"])
        self.assertFalse(result["paymentsInitiated"])
