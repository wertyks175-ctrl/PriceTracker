# Main Plan — Price Tracker

## Project Overview
A Python-based web scraper and price tracker that monitors product prices and availability across websites, stores history, and sends Telegram alerts when targets are hit. Includes a local web dashboard for browsing data and managing alerts.

**One-line goal:** Select suitable options (price, availability, etc.) for your own purchases automatically.

---

## Sub-Plans (detailed work tracked there)
| Plan | File | Status |
|---|---|---|
| Backend | [plan_backend.md](plan_backend.md) | [x] Complete (all phases done) |
| Frontend | [plan_frontend.md](plan_frontend.md) | [x] Complete (all phases done) |
| Telegram Integration | [plan_telegram.md](plan_telegram.md) | [x] Complete (core done, bot commands deferred) |

---

## Overall Progress

### Milestone 1 — Core Backend Working
> Scraper runs, data lands in SQLite, logs are clean.

- [x] Environment set up, dependencies installed
- [x] Database schema created and tested
- [x] Playwright scraper fetches real product pages (darwin.md + maximum.md confirmed live)
- [x] BeautifulSoup extracts name, price, availability correctly (selectors verified via HTML dumps)
- [x] Price history saved to DB per scrape cycle
- [x] Scheduler runs scraper on a defined interval

**Ref:** [plan_backend.md](plan_backend.md) — Phases 1–4

---

### Milestone 2 — Data Processing & Export
> Reports generate correctly from stored data.

- [x] Pandas loads price history from SQLite
- [x] Min/max/avg and % change calculated correctly
- [x] CSV export working
- [x] Excel export working
- [x] Summary report generated per product

**Ref:** [plan_backend.md](plan_backend.md) — Phase 5

---

### Milestone 3 — Telegram Notifications Live
> Get a real notification on phone when a price drops.

- [x] Bot created, token stored in `.env`
- [x] Price drop notification sent and received
- [x] Back-in-stock notification sent and received
- [x] No duplicate notifications for the same alert
- [x] Error handling and retry in place

**Ref:** [plan_telegram.md](plan_telegram.md) — Phases 1–5

---

### Milestone 4 — Frontend Dashboard Working
> Can browse product list and price history in a browser.

- [x] Flask app starts and serves pages
- [x] Shops tab pre-seeded with Darwin + Maximum (read-only)
- [x] Products tab groups same phone across shops by name (Darwin + Maximum prices side by side)
- [x] DB seeded with 13 phone models (real product URLs from HTML dumps)
- [x] Price history chart renders on product detail page (modal with Chart.js)
- [x] Search tab shows all products with price, availability, trend, last checked
- [ ] Export triggered from UI

**Ref:** [plan_frontend.md](plan_frontend.md) — Phases 1–5

---

### Milestone 5 — Integration & Polish
> All components run together reliably.

- [ ] Single entry point (`main.py`) starts backend + scheduler + frontend
- [ ] All components share the same SQLite DB without conflicts
- [ ] `.env` drives all secrets and config (no hardcoded values)
- [ ] README written with setup and usage instructions
- [ ] Tested end-to-end: scrape → store → notify → view in dashboard

---

## Tech Stack Summary
| Layer | Technology |
|---|---|
| Browser automation | Playwright (headless Chromium) |
| HTML parsing | BeautifulSoup4 |
| Database | SQLite3 |
| Scheduling | schedule |
| Data processing | pandas |
| Notifications | python-telegram-bot |
| Web dashboard | Flask + Jinja2 + Chart.js |
| Logging | Python built-in logging |
| Config / secrets | python-dotenv (`.env`) |

---

## Suggested Build Order
1. Backend first (Phases 1–4) — everything depends on data flowing in
2. Telegram notifications second — high value, low complexity
3. Data export (Backend Phase 5) — useful standalone
4. Frontend last — nice to have, builds on top of stable data layer

---

## Open Questions (cross-cutting)
- ~~Which websites will be tracked at launch?~~ → darwin.md + maximum.md, phones category
- Will this run on a local machine 24/7 or on a server/VPS?
- Should the app support multiple users or just one personal account?
