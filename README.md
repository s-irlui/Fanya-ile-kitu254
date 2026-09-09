# Fanya ile kitu254

A Kenyan-inspired creator support platform. Fans buy creators small support bundles called `vitu` at KES 50 each through a local M-Pesa sandbox flow.

## Project Structure

```text
Fanya-ile-kitu254/
|-- backend/
|   `-- server.py          # Python API server, auth, creator profiles, tips, sandbox M-Pesa
|-- frontend/
|   `-- public/
|       |-- index.html     # App shell
|       |-- styles.css     # Kenyan flag themed responsive UI
|       `-- app.js         # Frontend routing, forms, dashboard, tipping flow
|-- .gitignore
`-- README.md
```

Runtime data is created automatically at `backend/data/db.json` and is ignored by Git.

## Run Locally

```bash
cd /home/user1sirlui/ft17/fanyailekitu254
python3 backend/server.py
```

Open `http://localhost:3000`.

## Demo Account

- Email: `amani@example.com`
- Password: `Password1!`
- Public page: `/u/amani`

## Features

- Creator signup, login, logout, and session persistence
- Public creator profile pages
- Explore creators page
- KES 50 support bundles: 1, 2, 3, 4, 5, and 10 vitu
- Simulated M-Pesa checkout with confirmation codes
- Creator dashboard with totals, support messages, profile editing, and share link
- JSON-backed local persistence in `backend/data/db.json`

The payment layer is intentionally sandboxed. Replace the `/api/creators/:username/tips` handler with Safaricom Daraja STK Push calls when real credentials are available.
