# Rusvine Cloudflare test (separate branch)

This is an isolated webhook prototype. The existing Python bot on `main` is unchanged.

## What this test version does
- Responds to Telegram `/start`, `/health`, and `/admin` with test messages.
- Acknowledges callback queries immediately.
- Provides `GET /health` for a simple health check.
- Accepts Telegram webhook updates at `POST /telegram`.

## Important limitations
This is NOT the full Rusvine bot. It does not yet include signal scanning, SQLite user/subscription storage, admin approval workflows, strategy settings, reports, or signal tracking. Do not switch the production Telegram bot to this Worker until those features are ported and tested.

## Cloudflare Pages/Workers Git build settings
- Root directory: `/`
- Build command: leave empty
- Deploy command: `npx wrangler deploy`
- Branch: `cloudflare-test`

## Required Worker secrets
Set these in Worker Settings > Variables and Secrets:
- `BOT_TOKEN`: Telegram bot token (secret)
- `WEBHOOK_SECRET`: a long random secret (secret; optional for local health check, recommended for Telegram webhook)

## After deployment
1. Open `https://YOUR-WORKER-DOMAIN/health`; expect JSON with `ok: true`.
2. Set the Telegram webhook to `https://YOUR-WORKER-DOMAIN/telegram` with the same `WEBHOOK_SECRET` as Telegram's `secret_token`.
3. Test in a separate test bot first. Do not point the live bot at this prototype while the Python bot is still polling with getUpdates.
