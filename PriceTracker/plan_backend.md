# Backend Plan — Price Tracker

## Goal
Scrape product data from websites (including JS-rendered pages), store price history in SQLite, and expose processed data for other components.

---

## Status: [x] Complete — all phases done

---

## Phases

### Phase 1 — Project Structure & Environment
- [x] Define folder structure (`scraper/`, `db/`, `models/`, `utils/`, `exports/`, `logs/`)
- [x] Set up `requirements.txt` with all dependencies
- [x] Configure `logging` (file + console handlers, log rotation) → `utils/logger.py`
- [x] Create base config file → `config.py` (env-driven via `.env` / `python-dotenv`)

### Phase 2 — Database Layer (SQLite3)
- [x] Design schema:
  - `products` table — name, URL, category, date added
  - `price_history` table — product_id, price, currency, availability, timestamp
  - `alerts` table — product_id, target price, triggered flag
- [x] Create `db/database.py` — connection manager, table initialization (`init_db`)
- [x] Write CRUD helpers: `upsert_product`, `insert_price`, `get_price_history`, `get_latest_price`, `upsert_alert`, `mark_alert_triggered`
- [x] Add index on `product_id + timestamp` for efficient range queries

### Phase 3 — Scraper Engine (Playwright + BeautifulSoup)
- [x] Set up Playwright (async, Chromium headless) → `scraper/browser.py`
- [x] Create `scraper/browser.py` — launch browser, navigate, wait for JS to settle, retry logic
- [x] Create `scraper/parser.py` — BeautifulSoup extraction: name, price (MDL "3 499 lei" format), availability ("Nu este în stoc")
- [x] Support target sites via `scraper/sites.py` profiles: **darwin.md** + **maximum.md** (confirmed live)
- [x] Add retry logic (exponential backoff, MAX_RETRIES) and error handling per page
- [x] Create `scraper/runner.py` — scrape cycle orchestration + DEBUG_HTML_DUMP mode for selector discovery
- [x] Refine CSS selectors via HTML dumps — all selectors verified live
  - darwin.md: `div.price-new`, `div.price-old`, `a[class*='stretched-link']`
  - maximum.md: `div.product__item__price-current`, `div.product__item__price-old`, `div.product__item__title`
- [ ] Handle pagination / "load more" (deferred — not needed for single product pages)

### Phase 4 — Scheduling & Orchestration
- [x] Create `scheduler.py` using `schedule` library
- [x] Define scrape interval via config (`DEFAULT_SCRAPE_INTERVAL_MINUTES`)
- [x] Run scheduler as a blocking loop with graceful shutdown (SIGINT/SIGTERM handling)
- [x] Log each scrape cycle start/end and any failures

### Phase 5 — Data Processing & Export (Pandas)
- [x] Create `exports/reporter.py`
- [x] Load price history from SQLite into a DataFrame
- [x] Calculate: min/max/avg price, price change %, trend direction
- [x] Export to CSV and Excel (`.xlsx`) on demand or on schedule
- [x] Generate per-product summary report

---

## Dependencies
| Library | Purpose |
|---|---|
| `playwright` | Headless browser for JS-rendered pages |
| `beautifulsoup4` | HTML parsing and data extraction |
| `sqlite3` | Built-in — price history storage |
| `schedule` | Periodic scraping jobs |
| `pandas` | Data analysis and CSV/Excel export |
| `openpyxl` | Excel file writing (pandas dependency) |
| `logging` | Built-in — execution logs and error tracking |

---

## Open Questions
- ~~Which specific sites will be scraped?~~ → darwin.md + maximum.md (phones category, MDL)
- ~~CSS selectors~~ → confirmed via live HTML dumps
- Should scrapers run concurrently (async Playwright) or sequentially? Currently sequential (safe for now)
