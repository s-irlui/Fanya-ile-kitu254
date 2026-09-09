# Fanya ile kitu254

A Kenyan-inspired creator support platform. Fans buy creators small support bundles called `vitu` at KES 50 each through a local M-Pesa sandbox flow.

## Run

```bash
python3 server.py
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
- JSON-backed local persistence in `data/db.json`

The payment layer is intentionally sandboxed. Replace the `/api/creators/:username/tips` handler with Safaricom Daraja STK Push calls when real credentials are available.
