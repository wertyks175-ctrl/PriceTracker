# Frontend Plan — Price Tracker

## Goal
A simple local web dashboard with three tabs: manage shops (URLs), manage tracked products, and view live search results with manual Telegram notification support.

---

## Status: [x] Complete

---

## Approach
Lightweight local web UI using **Flask** serving server-rendered HTML templates. No heavy JS framework — Bootstrap via CDN for layout/tabs, minimal JS only where needed. Runs locally alongside the backend.

---

## Tabs & Pages

### Tab 1 — Shops
> Manage the list of websites (shops) where products will be searched and scraped.

- [x] Table of all saved shops: name, URL, date added, active toggle
- [x] Add new shop form: shop name + base URL + optional notes
- [x] Edit existing shop (inline or modal): update name, URL
- [x] Delete / deactivate shop (deactivate keeps history, delete removes)
- [x] Shops stored in `shops` table in SQLite

---

### Tab 2 — Products
> Manage the list of products to search and track across the configured shops.

- [x] Table of all tracked products: name, category, target price, shops assigned, date added
- [x] Add new product form:
  - Product name / search keyword
  - Category (optional)
  - Target price threshold (triggers alert when price ≤ this)
  - Select which shops to search in (multi-select from Shops list)
- [x] Edit existing product: update any field
- [x] Delete product (with confirmation prompt)
- [x] Products stored in `products` table in SQLite

---

### Tab 3 — Search
> View currently tracked products and their latest scraped data. Send Telegram notifications manually.

- [x] Table of all tracked products with latest data, sorted by name ascending by default
  - Columns: product name, shop, current price, target price, availability, last checked, price trend (↑ / ↓)
  - Color-coded rows: green if price ≤ target, red if unavailable
- [x] Pagination: configurable page size (e.g. 20/50/100 rows), prev/next controls, current page indicator
- [x] Sort controls: sortable by name (default asc), price, availability, last checked
- [x] Per-row "Notify" button — sends a manual Telegram notification for that product immediately
- [x] "Notify All" button at top — sends a Telegram summary for all tracked products at once
- [x] Price history expandable row or modal (Chart.js line chart) per product
- [x] "Run Scrape Now" button — triggers an immediate scrape cycle outside the schedule

---

## Phase Plan

### Phase 1 — Framework & Layout
- [x] Create `frontend/app.py` — Flask app entry point
- [x] Set up `templates/` and `static/` directories
- [x] Base template with Bootstrap tab navigation (Shops / Products / Search)
- [x] Connect to the same SQLite database as the backend
- [x] Error pages (404, 500) and flash messages for user actions

### Phase 2 — Shops Tab
- [x] Route + template for shops list
- [x] Add/edit shop form with validation
- [x] Delete/deactivate action with confirmation

### Phase 3 — Products Tab
- [x] Route + template for products list
- [x] Add/edit product form (includes shop multi-select)
- [x] Delete action with confirmation

### Phase 4 — Search Tab
- [x] Route + template for search results table (default sort: name asc)
- [x] Pagination logic: page number + page size as query params, total count from DB
- [x] Sort controls wired to query params
- [x] Per-row "Notify" button — calls Telegram notifier for that product
- [x] "Notify All" button — calls Telegram notifier for all products
- [x] "Run Scrape Now" button — triggers backend scrape cycle
- [x] Price history chart (Chart.js) per product (modal or expandable row)

### Phase 5 — Polish
- [x] Responsive layout (Bootstrap CDN)
- [x] Flash messages: "Shop saved", "Notification sent", "Scrape started", etc.
- [ ] Auto-refresh Search tab every N minutes (configurable, via meta refresh or JS)
- [x] Empty state messages when no shops / products / results exist yet

---

## Dependencies
| Library | Purpose |
|---|---|
| `flask` | Local web server and routing |
| `jinja2` | HTML templating (bundled with Flask) |
| Bootstrap (CDN) | Tab layout, tables, forms, modals — no install |
| Chart.js (CDN) | Price history line charts — no install |

---

## Open Questions
- Should "Run Scrape Now" scrape all products or just the one in the row? → All products
- Should the Search tab show only products with at least one price record, or all products including newly added ones? → All products (no-data rows show —)
- Is authentication needed, or is local-only access sufficient? → Local-only

## Implementation Notes
- `frontend/app.py` — Flask entry point; run with `.venv/bin/python frontend/app.py`
- DB schema updated: `shops` table added; `products` gains `shop_id` and `target_price` columns via `migrate_db()`
- Async scraper/notifier called from sync Flask routes via `asyncio.new_event_loop()` or `asyncio.run()` in a background thread
- `domain` Jinja2 filter strips URL to hostname for display
