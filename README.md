> **Updated implementation:** Start here: [Launch and operations guide](LAUNCH.md). Run from the repository root with `npm run dev` after installing backend dependencies into `.venv`. The launcher starts the API, worker and frontend with matching origins. Real payments remain disabled until configured.

# Fanya ile kitu 254

Creator support for Kenya, keeping the existing React frontend and Kenyan visual style.

## Run locally

Requirements: Python 3.10+ and Node 22.12+ (Node 24 recommended).

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
npm --prefix frontend ci
# Starts API, worker and frontend together. This moves no money.
PAYMENT_MODE=simulation DATABASE_PATH=backend/data/simulation.sqlite3 npm run dev
```

Open http://localhost:5173 and create an account. Existing private settings in
.env are loaded automatically; process environment variables take priority.
There are no seeded public accounts or invented balances. Keep .env out of Git.

Use separate DATABASE_PATH files for simulation, Daraja sandbox and live.
`npm run check:setup -- --verify-sandbox` checks saved sandbox OAuth credentials
without initiating a payment. `npm run check:launch` reports missing live
configuration without exposing secrets or changing settings.

## Workflows

- Administrators use /admin; normal client accounts use /dashboard. Roles are
  enforced by the backend and assigned only through the private operator command.

- Creators register, sign in, edit their page and share /u/username.
- Discovery and homepage cards use actual registered creators.
- Profile QR codes are generated in the browser and downloadable as PNG.
- Guests contribute preset KES 50 bundles or a custom whole-shilling amount
  from KES 10 to 150,000, with a name, message and optional anonymity.
- Checkout starts pending. Only confirmed payments count toward balances.
  Simulation requires explicitly choosing success or cancellation.
- Private transaction history supports status filtering, search and CSV export.
- Withdrawals start at KES 500 and require the creator's current password.
  The payout number is snapshotted when requested. Reservations prevent
  concurrent withdrawals from overdrawing the balance.
- Settings persist account details and notification preferences. Email/phone and
  password changes require the current password.
- Password reset links expire after 30 minutes, work once, and revoke sessions.

Supporter and payout notifications are queued for the worker to deliver over SMTP.
Phone verification supports configured Twilio SMS. Simulation messages stay local.
Creators can upload photos and request closure; final closure is operator-reviewed.
See LAUNCH.md for setup, supported behavior and remaining external launch steps.

## M-Pesa collection

Reference behavior was reviewed from https://buymesoda.com/ and its FAQ.
The public pages differ about direct payouts versus wallet withdrawals; this app
uses a creator wallet and withdrawal requests with a KES 500 minimum.
Unit price and fee configuration are independent of Buy Me a Soda.

Daraja integration follows Safaricom's official SDK:
https://github.com/safaricom/mpesa-php-sdk/blob/master/src/Mpesa.php

Use PAYMENT_MODE=daraja-sandbox with your Daraja sandbox credentials, shortcode,
passkey, and a publicly reachable HTTPS MPESA_CALLBACK_URL. Set
MPESA_CALLBACK_SECRET to a random value of at least 32 characters. Keep callback
paths out of reverse-proxy access logs. A callback's secret, checkout ID,
phone, amount, receipt uniqueness and upstream STK Query result are checked
before crediting a creator. Duplicate notifications cannot credit twice.

Use PAYMENT_MODE=daraja-live only after your own sandbox acceptance tests and
provider onboarding. Saved credentials passed sandbox OAuth during this work.
OAuth verifies authentication only: completed collection, passkey correctness,
live merchant approval and payout acceptance still need provider tests.
Automated payment/payout tests mock external transfers.

Browser-generated request keys and secret checkout tokens allow safe retries and
private status polling. Dashboard balances, transaction history and payouts refresh
automatically every five seconds in visible tabs. Updates resume on reconnect or
focus and retain confirmed data during a temporary network outage. A provider timeout is marked for review and is never
automatically charged again. Lost callbacks remain pending: the worker now schedules
queries for known checkout references. Authenticated STK and payout callbacks are
stored before verification and replayed after transient failures or early arrival.
The operator recovery command records
verified evidence. Missing provider references still need provider investigation. Do not tell a supporter
to repay an uncertain charge without reconciling it with the provider.

## Withdrawals

In simulation mode the dashboard can explicitly simulate payout success/failure.
In Daraja modes requests reserve funds and enter an operator queue.
**Opt-in M-Pesa B2C disbursement is implemented in the worker** with destination
verification, a durable single-attempt claim, callback correlation and amount/phone
checks. It requires provider acceptance and AUTO_PAYOUTS=1. Uncertain attempts
stay reserved for review. With automation disabled, operators use their approved
provider channel and record the actual verified receipt locally:

```bash
python3 backend/manage.py list-withdrawals
python3 backend/manage.py settle-withdrawal WITHDRAWAL_ID --status paid --receipt REAL_PROVIDER_RECEIPT
# Only after verifying that no money was sent:
python3 backend/manage.py settle-withdrawal WITHDRAWAL_ID --status failed
```

The management command does not transfer money. Failed requests release reserved
funds. Paid requests remain deducted. An uncertain payout must remain requested
until the provider outcome is verified. Do not mark it failed merely for a timeout.

PLATFORM_FEE_BPS defaults to zero. A configured fee is rounded to whole shillings
and snapshotted on each tip; changes never alter old tips. Balances use confirmed
amount minus the recorded fee minus reserved/paid withdrawals.

## Password recovery

Configure SMTP_HOST, SMTP_PORT, SMTP_FROM and optionally SMTP_USER/SMTP_PASSWORD
for STARTTLS delivery. Without SMTP, recovery is disabled outside simulation.
Simulation writes the latest reset link to ignored backend/data/reset-outbox.txt
(or beside a configured DATABASE_PATH), never to an API response. Open that link
locally to test recovery. The UI uses the same generic response for existing and
unknown emails.

## Verification

```bash
.venv/bin/python -m unittest discover -s backend -v
cd frontend
npm run build
```

HTTP integration tests cover authentication/privacy, pending/failed/duplicate
payments, fee snapshots, concurrent withdrawals, callback verification and
password recovery. Responsive Chromium checks cover all 18 routes at 10 viewport widths from 320px
to 1920px, using long names, URLs and real test transactions. They also verify
mobile menu navigation and Escape-key focus behavior. All 180 layout checks pass, plus browser workflows for automatic balances, payment/payout receipts, reconnect
recovery, verification, support, uploads, QR posters, metadata and language selection.
Phone and desktop screenshots were inspected.

To run the responsive checks (build the frontend first):
```bash
cd frontend
PLAYWRIGHT_BROWSERS_PATH=../.qa-tools/browsers npx playwright install chromium --only-shell
npm run test:responsive
```
On Linux, install any missing browser runtime libraries using Playwright's
`npx playwright install-deps chromium` command if needed. Set
`RESPONSIVE_SCREENSHOTS=1` to save representative screenshots in ignored
`.qa-tools/`. The runner starts and stops its own API with a separate test
database; it does not use your normal accounts or move money.

## Serving a build

```bash
cd frontend
npm ci
npm run build
cd ..
APP_ORIGIN=http://localhost:3000 PAYMENT_MODE=simulation python3 backend/server.py
```

The API serves frontend/dist with SPA route fallback. For real hosting, put it
behind an HTTPS reverse proxy, bind it to loopback, set APP_ORIGIN to the exact
public origin, restrict access to the operator CLI, and persist DATABASE_PATH on
local durable storage. Same-origin HttpOnly cookies are used; passwords and reset
and session tokens are hashed at rest. SQLite transactions serialize balance
changes. Treat this as a single-node app; backups must include a consistent
SQLite snapshot (including WAL state), not a copy of only an actively written DB.

External launch work remaining: configured provider/SMS/SMTP credentials, real
sandbox/live acceptance, public hosting/DNS, reviewed business policies, off-server
backup schedules and monitoring alerts, and physical-device/creator pilot testing.
Automatic reversal submission, partial refunds and full
site translation remain follow-up work; operator-reviewed full refunds are supported. This implementation is not a claim of full
feature parity with another service's private backend.
