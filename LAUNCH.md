# Launch and operations guide

This checkout now includes a background worker, verified destinations, payout submission, support cases, uploads, creator insights, sharing tools, and a production WSGI entrypoint. Provider adapters are implemented and tested with mocks. This is not evidence of live provider acceptance or a completed deployment.

## Local use

From the repository root:

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
npm --prefix frontend ci
npm run dev
```

The root command starts the API, worker and frontend together with one matching origin. It uses .venv when present, stops only its own processes, and refuses occupied ports instead of killing someone else's server. Stop old API/Vite terminals before starting. Default payments remain disabled.

For an explicit no-money test environment:

```bash
PAYMENT_MODE=simulation DATABASE_PATH=backend/data/simulation.sqlite3 npm run dev
```

Open http://localhost:5173. A custom frontend port is supported with DEV_FRONTEND_PORT=5174. API PORT can also be customized; the launcher updates Vite's proxy. Do not open 127.0.0.1 when APP_ORIGIN is localhost.

Simulation verification codes and notification messages are written to the database directory's private outbox/ folder by the worker. Password recovery continues to use reset-outbox.txt. These files contain secrets: do not publish them. No SMS, email or money is sent in simulation.

## Private Daraja credential entry

Run npm run setup:mpesa to open a local-only entry service, then use its complete localhost link. Paste Consumer Key, Consumer Secret and Passkey into the private form. It writes .env with restrictive permissions, retains existing settings, fills sandbox shortcode 174379, and never enables real payments. Setup expires after 20 minutes; restart it if the link expires. Credentials are never printed in responses or logs.

Run npm run check:setup to report only which settings are present. Add -- --verify-sandbox to validate Consumer Key/Secret with sandbox OAuth without starting a payment. A successful OAuth check does not verify the passkey, merchant approval or a completed payment.

The root launcher and API now read .env automatically; explicit process variables win. Automated tests disable local dotenv loading so private settings are not pulled into test environments.

A callback-only tunnel helper is available through npm run sandbox:callbacks after installing the official, checksum-verified cloudflared binary in .qa-tools/bin/cloudflared. It exposes only the authenticated STK callback path and forwards to local API port 3010. It does not expose app pages or the credential setup service. Starting this tunnel routes callback payloads through Cloudflare. Run it only when you intend to route sandbox callbacks through that service. No real-money activation is implied. Quick Tunnel addresses change and are for development only; stopping the helper clears the callback base it configured.

Once credentials and a working callback are ready, launch a separate sandbox instance:

```bash
PAYMENT_MODE=daraja-sandbox DATABASE_PATH=backend/data/daraja-sandbox.sqlite3 DEV_FRONTEND_PORT=5180 PORT=3010 npm run dev
```

Stop the earlier simulation preview on those ports first. Do not reuse its database. This instance still uses Safaricom sandbox, not real funds. Approved production credentials, a business shortcode and stable HTTPS hosting are separate launch requirements.

## Check the current configuration

Run `npm run check:launch` before a proposed live launch. It reports missing
setting names and booleans only, sends no payments and leaves .env unchanged.
Use `npm run check:launch -- --target sandbox` for sandbox configuration.
A passing result establishes configuration completeness only, not merchant
approval, provider acceptance, DNS reachability or a deployed service.

## Configure external services

Copy .env.example to .env. Set values on your machine or hosting secret store, never in Git or chat.

- Collection: approved Daraja consumer credentials, shortcode and passkey, callback URL and random callback secret.
- Payouts: approved B2C initiator, encrypted security credential, B2C shortcode and HTTPS callback base.
- Email: STARTTLS SMTP host, sender, login and password.
- Phone verification: Twilio account SID, auth token and a sender authorized for Kenya.
- Public site: APP_DOMAIN, matching HTTPS APP_ORIGIN, operator identity, support email, actual payout timing, and fees.
- Policies: review the draft terms/privacy notice, replace incomplete retention commitments, and set POLICY_STATUS=approved only after review.

The app does not create a Safaricom merchant account, approve B2C permissions, establish provider float, verify a creator's legal identity, register a business, or obtain legal advice. Email/phone verification proves access to a destination, not KYC.

Use a separate database for simulation, sandbox and live. Never convert simulation balances into real money.

## Provider acceptance before real-money launch

Record evidence for each scenario in a staging environment with real sandbox credentials:
1. STK success: exact amount/phone/receipt credited once.
2. Cancellation, invalid PIN, insufficient funds, delayed callback and duplicate callback.
3. Initiation timeout: checkout stays under review, never automatically charged again.
4. Query success without a receipt: no balance credit without validated callback or operator evidence.
5. B2C success: correct destination/amount, receipt shown, repeated callback has no extra effect.
6. B2C timeout, transport failure and process crash: funds stay reserved, never automatically resubmitted.
7. Actual email and Kenya SMS delivery, expiry, incorrect codes and destination changes.
8. Refund/reversal performed through an approved provider channel and recorded with its actual receipt.
9. A consistent backup restored into an isolated environment, plus a monitored outage/recovery drill.

Then complete the provider's live approval process and run a controlled live acceptance exercise with authorized accounts and amounts. Automated tests in this repository mock providers; they do not replace these steps.

## Deploy on one server with durable storage

Selected recommendation: [DigitalOcean setup](deploy/DIGITALOCEAN.md). Suggested domain: fanyailekitu254.co.ke, subject to availability and registration. No hosting or domain purchase has been made.


Docker Compose runs Gunicorn, the worker and Caddy HTTPS with one persistent SQLite volume.

1. Arrange a server, domain/DNS pointing to it, ports 80/443 and off-server encrypted backup storage.
2. Complete .env, including APP_DOMAIN without a scheme and APP_ORIGIN with https://.
3. Back up any existing database before applying additive schema updates.
4. Run docker compose config --quiet, then docker compose up --build -d.
5. Check docker compose ps and the public /api/health endpoint.
6. Enable external uptime checks and alerts. Do not scale this SQLite deployment across independent hosts.
7. Keep AUTO_PAYOUTS=0 until acceptance is complete. Enabling it authorizes the worker to send real payouts in live mode.

Caddy overwrites X-Real-IP and the API only trusts the configured internal proxy network. The API port is not published. If the configured Docker subnet conflicts with your network, change both the Compose subnet and TRUSTED_PROXY_NETWORKS together.

Access logging is disabled because callback paths carry bearer secrets. Redact callback URLs and verification tokens from any host, proxy, APM or error logging you add. Never log request bodies, credentials, mobile numbers or session cookies.

The container recipe and configuration are provided; a Docker build and public deployment still need to be exercised on the selected host.

## Monitor and investigate

Load the same environment as the API before CLI commands:

```bash
set -a
. ./.env
set +a
.venv/bin/python backend/operations.py status
.venv/bin/python backend/operations.py list-review
.venv/bin/python backend/operations.py list-cases
```

For Compose, use docker compose exec api python backend/operations.py status.

Monitor HTTP health, worker heartbeat (alert if older than two minutes), oldest pending/review payment, payout age, queued/failed messages, open support requests, provider float and disk capacity. The status command exposes queue counts and heartbeat to operators; public health does not reveal customer records. Configure alert delivery in your monitoring service.

A worker failure must be investigated even while HTTP health is green. Notification delivery is at least once: retry after a lost SMTP/SMS acknowledgement may produce a duplicate notification. Financial sends are deliberately not retried automatically after ambiguity.

### Payment reconciliation

The API durably stores authenticated STK results before querying the provider, including results that arrive before their checkout ID is saved; the worker replays them after correlation and upstream verification. Payout results arriving before their submission response are likewise stored and replayed against the saved conversation, destination and amount. Neither path resubmits a payment. Provider calls release the database lock while waiting. The worker queries known pending checkout references every five minutes. It never creates another STK charge. Confirmed query success without amount/phone/receipt evidence remains review. Unknown provider references need provider investigation.

After checking the actual provider transaction record, recover a known checkout:

```bash
.venv/bin/python backend/operations.py recover-payment CHECKOUT_ID --receipt ACTUAL_RECEIPT --amount 500 --phone 254712345678 --verified-provider-record
```

This requires upstream query success as well as the operator's verified receipt/amount/phone evidence. It records an audit event. Never use guessed evidence.

### Payouts

AUTO_PAYOUTS=1 lets the worker claim each eligible withdrawal exactly once before making an external call. Both destinations must be verified and the request's snapshotted phone must still match the account. B2C callbacks use a random per-attempt token plus provider conversation, amount, phone and receipt checks.

An uncertain submission remains reserved for human review. A crash after claim deliberately prevents automatic resend. A provider failure callback also goes to review; only an independently verified no-payment outcome should release funds.

```bash
.venv/bin/python backend/manage.py list-withdrawals
.venv/bin/python backend/manage.py settle-withdrawal WITHDRAWAL_ID --status paid --receipt ACTUAL_PAYOUT_RECEIPT
# Only after independently confirming no payment occurred:
.venv/bin/python backend/manage.py settle-withdrawal WITHDRAWAL_ID --status failed
```

These settlement commands do not transfer money. Do not send a payout manually while its automatic submission may be in progress.

### Refunds

Refunds are operator-reviewed full refunds. Reserve funds first:

```bash
.venv/bin/python backend/operations.py request-refund CHECKOUT_ID --reason "Verified duplicate contribution"
```

The creator's net amount is removed from available earnings once. The platform must cover any previously deducted platform fee to return the full contribution. Insufficient creator funds stop the reservation and need manual recovery resolution.

Use the approved provider reversal channel, verify the actual final outcome, then record it:

```bash
.venv/bin/python backend/operations.py settle-refund CHECKOUT_ID --receipt ACTUAL_REFUND_RECEIPT
```

No CLI refund command sends funds or claims a refund succeeded before verification. Automatic Daraja reversal submission and partial refunds are not implemented.

### Support and account reviews

```bash
.venv/bin/python backend/operations.py reply-case CASE_ID --message "We checked your payment; here is the outcome." --close
.venv/bin/python backend/operations.py restrict-account USERNAME --reason "Payment investigation"
.venv/bin/python backend/operations.py restore-account USERNAME --reason "Review resolved"
```

A reply appears in the creator's account and queues an email. Guests get replies by email. Restrictions hide public pages and prevent new withdrawals while keeping sign-in and support available. These commands are operator-only, audited, and should be limited by server access.

Creators request account closure in Account & support. After balances, requested refunds, payouts and uncertain payments are resolved:

```bash
.venv/bin/python backend/operations.py close-account USERNAME --reason "Requested by account owner"
```

Closure revokes sessions, removes uploaded photos, resets credentials and pseudonymizes the public account. Necessary financial/support records remain; have the retention and erasure procedure reviewed before launch. Remaining balances below KES 500 are supported through the final-balance payout request on the closure page. It reserves the whole available balance for operator settlement. Use list-closure-payouts, send through the approved provider channel, verify the outcome, then settle-closure-payout PAYOUT_ID --status paid --receipt ACTUAL_RECEIPT. Use --status failed only after verifying no payment occurred. These commands record outcomes and do not send money. Pending final payouts block closure.

## Backups and restore rehearsal

```bash
.venv/bin/python backend/operations.py backup /secure/backups/app-2026-11-04.sqlite3
```

Uses SQLite's backup API, including a consistent view of WAL transactions. Copy the resulting file to encrypted off-server storage and apply an explicit retention schedule. The worker takes a daily integrity-checked local snapshot when BACKUP_DIRECTORY is set; Compose enables /data/backups. Off-server encrypted copying, backup retention and alerts need deployment configuration. Monitor storage capacity: snapshots are not automatically deleted.

Restore only to a NEW isolated location first. Keep PAYMENT_MODE consistent with the backup, AUTO_PAYOUTS=0, SMTP and SMS credentials absent, and network access to payment providers blocked. Start a read-only review instance, check accounts/ledger totals and run SQLite PRAGMA integrity_check. Never run the worker against a restored live backup until duplicate-send risks have been reviewed. Stop API and worker before replacing an active production database; retain the original file and WAL for rollback.

## Pilot and product follow-up

Invite a small group of consenting Kenyan creators after acceptance. Measure sign-up completion, time to publish a page, contributions completed, time to confirmed payout, support turnaround, and repeat creator usage. Test on physical Android/iPhone devices and Kenyan mobile networks; automated Chromium widths cannot prove physical-device behavior.

The site includes English/Swahili navigation and selected help/checkout copy. Full translation of every screen and server message remains editorial work. Creator insights count approximate visits and confirmed/initiated checkout conversion, not unique people or a guaranteed attribution model.

Photo uploads, QR downloads, event posters, native/WhatsApp sharing and server-rendered creator preview metadata are implemented. Social platforms may cache previews. Broader payment methods and memberships remain later product work, as originally proposed.

Technical references used for implementation:
- Safaricom SDK: https://github.com/safaricom/mpesa-php-sdk
- Twilio message API: https://www.twilio.com/docs/messaging/api/message-resource
- Pillow image API: https://pillow.readthedocs.io/en/stable/reference/Image.html
- Gunicorn deployment: https://gunicorn.org/deploy/
- Caddy reverse proxy: https://caddyserver.com/docs/caddyfile/directives/reverse_proxy

## Scan a creator QR on the same Wi-Fi

Localhost links cannot be opened from another device. LAN preview advertises the
computer's Wi-Fi URL through /api/config so QR artwork, posters, copy-link and
WhatsApp sharing all use the same reachable creator address.

On Windows/WSL, run scripts/enable-lan.ps1 in an Administrator PowerShell once.
It forwards only Wi-Fi TCP 5173 to WSL and allows only local-subnet traffic on the
Wi-Fi interface. It does not change the network category or router settings.
Administrator approval is required; cancellation leaves Windows unchanged.

Then start from Ubuntu/WSL:
```bash
cd ~/ft17/Fanya-ile-kitu254
PAYMENT_MODE=simulation DATABASE_PATH=backend/data/simulation.sqlite3 npm run dev:lan
```

Keep both devices on the same Wi-Fi, open the printed Wi-Fi URL, and regenerate
any downloaded QR/poster. Old localhost QR images do not update automatically.
Guest/isolated Wi-Fi may block communication between devices. Rerun the Windows
helper if the PC or WSL address changes. Disable this Windows forwarding and
firewall exception with scripts/enable-lan.ps1 -Disable as Administrator.

LAN preview uses HTTP for local testing and refuses live payment mode. Browser
request IDs use cryptographic getRandomValues so phone checkout works even when
the secure-context randomUUID API is unavailable. Normal public deployment still
requires HTTPS.

## Administrator versus creator accounts

Public signup always creates a creator account. Creators see /dashboard and only
their own private earnings and support requests. Supporters can contribute as
guests. Administrators use /admin to view platform-wide accounts, contributions,
payouts, support cases and activity. Admin mutations require the administrator's
current password and are recorded in the audit log. There is no public admin
registration or HTTP role-assignment endpoint.

From the trusted server terminal, with the SAME database/mode as the running app:
```bash
PAYMENT_MODE=simulation DATABASE_PATH=backend/data/simulation.sqlite3 .venv/bin/python backend/operations.py set-role YOUR_USERNAME --role admin
```

Sign in again after assignment. Role changes invalidate existing sessions.
Use --role creator to remove admin privileges. Production roles must be assigned
separately in the production database. Restrict access to this operator command.
Admin status does not create real funds or enable Daraja production access.
