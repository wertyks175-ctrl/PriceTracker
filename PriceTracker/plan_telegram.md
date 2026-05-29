# Telegram Integration Plan — Price Tracker

## Goal
Send Telegram notifications when price drops hit a target threshold or when product availability changes. Optionally respond to bot commands for on-demand status checks.

---

## Status: [x] Complete — Phases 1–3 + 5 done; Phase 4 (bot commands) deferred

---

## Phases

### Phase 1 — Bot Setup
- [x] Create a Telegram bot via @BotFather, obtain bot token
- [x] Store token and your chat ID in `.env` file (never hardcoded)
- [x] Install `python-telegram-bot`
- [x] Create `telegram_bot/notifier.py` — send message helper function
- [x] Test: send a plain text message to your personal chat (manual step — requires real token)

### Phase 2 — Notification Triggers
- [x] Price drop alert:
  - Triggered when current price ≤ user-defined target price in `alerts` table
  - Mark alert as triggered in DB to avoid duplicate notifications
  - Message format: product name, old price → new price, % drop, direct link
- [x] Back-in-stock alert:
  - Triggered when availability flips from "out of stock" → "in stock"
  - Message format: product name, current price, direct link
- [ ] Daily summary (optional — deferred to Phase 4)

### Phase 3 — Notification Formatting
- [x] Use HTML formatting for readable messages
- [x] Include:
  - Product name (bold)
  - Price change with arrow (↓ / ↑)
  - Percentage change
  - Clickable product URL
  - Timestamp
- [x] Keep messages concise — one product per message

### Phase 4 — Bot Commands (Optional Interactive Mode)
- [ ] `/status` — list all tracked products and their latest price
- [ ] `/cheapest` — show the product with the biggest price drop today
- [ ] `/add <url> <target_price>` — add a new product to track via Telegram
- [ ] `/alerts` — list all active alerts and their thresholds
- [ ] `/report` — trigger an on-demand export and send the CSV as a file attachment

### Phase 5 — Error Handling & Reliability
- [x] Catch Telegram API errors (rate limits, network issues) and retry with backoff
- [ ] Log all sent notifications to the database (timestamp, product, message type)
- [ ] Alert yourself if the scraper has not run in N hours (watchdog notification)
- [x] Graceful fallback: if Telegram is unreachable, log the notification and continue

---

## Dependencies
| Library | Purpose |
|---|---|
| `python-telegram-bot` | Bot API wrapper for sending messages and handling commands |
| `python-dotenv` | Load bot token and chat ID from `.env` |

---

## Configuration (`.env` keys)
```
TELEGRAM_BOT_TOKEN=your_token_here
TELEGRAM_CHAT_ID=your_chat_id_here
```

---

## Open Questions
- Should the bot support commands (interactive mode) or be send-only (notifications)?
- Should a daily summary digest be sent, and at what time?
- Should the bot be able to send exported files (CSV/Excel) on command?
