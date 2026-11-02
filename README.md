# Fanya ile kitu 254

Creator support for Kenya, keeping the existing React frontend and Kenyan visual style.

## Run locally

Requirements: Python 3.10+ and Node 22.12+ (Node 24 recommended).

```bash
# Terminal 1 — explicit local simulation, no real money
PAYMENT_MODE=simulation APP_ORIGIN=http://localhost:5173 python3 backend/server.py

# Terminal 2
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173. Create your own account with a Kenyan M-Pesa number.
There are no seeded accounts, passwords, balances or fictional creators.

For environment-file configuration:
```bash
cp .env.example .env
# Edit .env, then load it into your shell:
set -a
. ./.env
set +a
python3 backend/server.py
```
Use separate DATABASE_PATH files for simulation, Daraja sandbox and live operation.
Startup rejects switching payment mode on a database containing transactions.
The default payment mode is disabled. Real secrets belong in environment variables;
never commit .env or runtime data.

## Workflows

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

Notification preferences are stored; supporter and payout notification email
delivery is not implemented. Account deletion requires operator assistance.
Profile photos currently use image URLs, not file uploads.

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
provider onboarding. No real Daraja call has been exercised in this checkout;
automated provider tests mock the external API. No credentials were supplied.

Browser-generated request keys and secret checkout tokens allow safe retries and
private status polling. A provider timeout is marked for review and is never
automatically charged again. Lost callbacks remain pending: scheduled
reconciliation and operational recovery for missing provider references are
still required before unattended production operation. Do not tell a supporter
to repay an uncertain charge without reconciling it with the provider.

## Withdrawals

In simulation mode the dashboard can explicitly simulate payout success/failure.
In Daraja modes requests reserve funds and enter an operator queue.
**Automatic M-Pesa B2C disbursement is not implemented.** Operators must send the
payout using their approved provider channel, verify its final status, and
record the actual receipt locally:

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
python3 -m unittest discover -s backend -v
cd frontend
npm run build
```

HTTP integration tests cover authentication/privacy, pending/failed/duplicate
payments, fee snapshots, concurrent withdrawals, callback verification and
password recovery. Responsive Chromium checks cover all 12 routes at 10 viewport widths from 320px
to 1920px, using long names, URLs and real test transactions. They also verify
mobile menu navigation and Escape-key focus behavior. All 120 layout checks pass.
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

Production work remaining: automatic provider payouts, scheduled reconciliation,
verified email/phone ownership and payout-destination verification, transaction
reversals/refunds, account closure, notification delivery, operational monitoring
and deployment/provider acceptance. This implementation is not a claim of full
feature parity with another service's private backend.
