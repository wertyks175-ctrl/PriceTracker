import os
import sqlite3
from contextlib import contextmanager
from typing import Generator

import config
from utils.logger import get_logger

logger = get_logger(__name__)

_DDL = """
CREATE TABLE IF NOT EXISTS shops (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    base_url    TEXT    NOT NULL UNIQUE,
    notes       TEXT,
    active      INTEGER NOT NULL DEFAULT 1,
    date_added  TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS products (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    url         TEXT    NOT NULL UNIQUE,
    category    TEXT,
    target_price REAL,
    shop_id     INTEGER REFERENCES shops(id),
    date_added  TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS price_history (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id  INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    price       REAL,
    currency    TEXT    NOT NULL DEFAULT 'USD',
    available   INTEGER NOT NULL DEFAULT 1,   -- 1 = in stock, 0 = out of stock
    timestamp   TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_price_history_product_ts
    ON price_history (product_id, timestamp);

CREATE TABLE IF NOT EXISTS alerts (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id      INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    target_price    REAL    NOT NULL,
    triggered       INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);
"""


def init_db() -> None:
    os.makedirs(os.path.dirname(config.DB_PATH) or ".", exist_ok=True)
    with _connect() as conn:
        conn.executescript(_DDL)
    logger.info("Database initialised at %s", config.DB_PATH)


@contextmanager
def _connect() -> Generator[sqlite3.Connection, None, None]:
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------------

def upsert_product(name: str, url: str, category: str | None = None) -> int:
    """Insert product or return existing id if URL already tracked."""
    with _connect() as conn:
        row = conn.execute("SELECT id FROM products WHERE url = ?", (url,)).fetchone()
        if row:
            return row["id"]
        cur = conn.execute(
            "INSERT INTO products (name, url, category) VALUES (?, ?, ?)",
            (name, url, category),
        )
        logger.info("Added product '%s' (id=%s)", name, cur.lastrowid)
        return cur.lastrowid


def get_all_products() -> list[sqlite3.Row]:
    with _connect() as conn:
        return conn.execute("SELECT * FROM products ORDER BY date_added DESC").fetchall()


def get_product(product_id: int) -> sqlite3.Row | None:
    with _connect() as conn:
        return conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()


# ---------------------------------------------------------------------------
# Price history
# ---------------------------------------------------------------------------

def insert_price(
    product_id: int,
    price: float | None,
    currency: str = "USD",
    available: bool = True,
) -> None:
    with _connect() as conn:
        conn.execute(
            "INSERT INTO price_history (product_id, price, currency, available) VALUES (?, ?, ?, ?)",
            (product_id, price, currency, int(available)),
        )
    logger.debug("Recorded price %.2f %s for product_id=%s", price, currency, product_id)


def get_price_history(product_id: int, limit: int = 500) -> list[sqlite3.Row]:
    with _connect() as conn:
        return conn.execute(
            """SELECT * FROM price_history
               WHERE product_id = ?
               ORDER BY timestamp DESC
               LIMIT ?""",
            (product_id, limit),
        ).fetchall()


def get_latest_price(product_id: int) -> sqlite3.Row | None:
    with _connect() as conn:
        return conn.execute(
            """SELECT * FROM price_history
               WHERE product_id = ?
               ORDER BY timestamp DESC
               LIMIT 1""",
            (product_id,),
        ).fetchone()


# ---------------------------------------------------------------------------
# Alerts
# ---------------------------------------------------------------------------

def upsert_alert(product_id: int, target_price: float) -> int:
    """Create a fresh (untriggered) alert for a product/price pair."""
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO alerts (product_id, target_price) VALUES (?, ?)",
            (product_id, target_price),
        )
        return cur.lastrowid


def get_active_alerts() -> list[sqlite3.Row]:
    with _connect() as conn:
        return conn.execute(
            "SELECT * FROM alerts WHERE triggered = 0"
        ).fetchall()


def mark_alert_triggered(alert_id: int) -> None:
    with _connect() as conn:
        conn.execute("UPDATE alerts SET triggered = 1 WHERE id = ?", (alert_id,))
    logger.info("Alert %s marked as triggered", alert_id)


# ---------------------------------------------------------------------------
# Migration — adds columns/tables that postdate the initial DDL
# ---------------------------------------------------------------------------

def migrate_db() -> None:
    with _connect() as conn:
        existing = {row[1] for row in conn.execute("PRAGMA table_info(products)").fetchall()}
        if "shop_id" not in existing:
            conn.execute("ALTER TABLE products ADD COLUMN shop_id INTEGER REFERENCES shops(id)")
        if "target_price" not in existing:
            conn.execute("ALTER TABLE products ADD COLUMN target_price REAL")
    logger.info("Database migration complete")


# ---------------------------------------------------------------------------
# Seed data
# ---------------------------------------------------------------------------

_SEED_SHOPS = [
    ("Darwin", "https://darwin.md/telefoane/smartphone", "Phones & electronics — MD"),
    ("Maximum", "https://maximum.md/ro/telefoane-si-gadgeturi/telefoane-si-comunicatii/smartphoneuri/", "Phones & electronics — MD"),
]

_SEED_PRODUCTS = [
    # (name, url, category, shop_base_url_fragment)
    # Darwin
    ("Apple iPhone 17 Pro 256GB", "https://darwin.md/smartphone-apple-iphone-17-pro-8-gb-256-gb-single-sim-5g-titanium-gray.html", "Smartphones", "darwin.md"),
    ("Apple iPhone Air 256GB", "https://darwin.md/smartphone-apple-iphone-17-air-8-gb-256-gb-single-sim-5g-light-blue.html", "Smartphones", "darwin.md"),
    ("Apple iPhone 16 128GB", "https://darwin.md/smartphone-apple-iphone-16-6-gb-128-gb-single-sim-5g-white.html", "Smartphones", "darwin.md"),
    ("Apple iPhone 15 128GB", "https://darwin.md/apple-iphone-15-128-gb-single-sim-5g-black.html", "Smartphones", "darwin.md"),
    ("Apple iPhone 13 128GB", "https://darwin.md/apple-iphone-13-4-gb-128-gb-midnight.html", "Smartphones", "darwin.md"),
    ("Samsung Galaxy S25 FE 256GB", "https://darwin.md/smartphone-samsung-galaxy-s25-fe-s731-8-gb-256-gb-dual-sim-5g-navy.html", "Smartphones", "darwin.md"),
    ("Samsung Galaxy S25 Ultra 512GB", "https://darwin.md/smartphone-samsung-galaxy-s25-ultra-s938-12-gb-512-gb-dual-sim-5g-titanium-white-silver.html", "Smartphones", "darwin.md"),
    ("Samsung Galaxy A56 256GB", "https://darwin.md/smartphone-samsung-galaxy-a56-a566-8-gb-256-gb-dual-sim-5g-awesome-pink.html", "Smartphones", "darwin.md"),
    ("Samsung Galaxy A26 128GB", "https://darwin.md/smartphone-samsung-galaxy-a26-a266-6-gb-128-gb-dual-sim-5g-mint.html", "Smartphones", "darwin.md"),
    ("Xiaomi 15T Pro 1TB", "https://darwin.md/smartphone-xiaomi-15t-pro-12-gb-1-tb-dual-sim-5g-mocha-gold.html", "Smartphones", "darwin.md"),
    # Maximum
    ("Apple iPhone 17 256GB", "https://maximum.md/ro/6943510/", "Smartphones", "maximum.md"),
    ("Samsung Galaxy S25 FE 256GB", "https://maximum.md/ro/6940698/", "Smartphones", "maximum.md"),
    ("Samsung Galaxy S26 256GB", "https://maximum.md/ro/6984926/", "Smartphones", "maximum.md"),
    ("Samsung Galaxy A36 256GB", "https://maximum.md/ro/6941882/", "Smartphones", "maximum.md"),
    ("Xiaomi 15T Pro 1TB", "https://maximum.md/ro/6912815/", "Smartphones", "maximum.md"),
]


def seed_db() -> None:
    """Seed shops and individual products on first run. Idempotent."""
    with _connect() as conn:
        # Remove stale category-URL products left over from early development
        conn.execute(
            "DELETE FROM products WHERE url IN (?, ?)",
            ("https://darwin.md/telefoane/", "https://maximum.md/ro/telefoane-si-gadgeturi/telefoane-si-komunikatii/smartphone"),
        )
        # Also catch any variant of those paths
        for pattern in ("%darwin.md/telefoane/%", "%maximum.md%smartphoneuri%"):
            rows = conn.execute("SELECT id, url FROM products WHERE url LIKE ? AND url NOT LIKE '%.html' AND url NOT LIKE '%/ro/%[0-9]%'", (pattern,)).fetchall()
            for row in rows:
                conn.execute("DELETE FROM products WHERE id = ?", (row["id"],))

        # Seed shops
        for name, base_url, notes in _SEED_SHOPS:
            exists = conn.execute("SELECT id FROM shops WHERE base_url = ?", (base_url,)).fetchone()
            if not exists:
                conn.execute("INSERT INTO shops (name, base_url, notes) VALUES (?, ?, ?)", (name, base_url, notes))
                logger.info("Seeded shop '%s'", name)

        # Resolve shop IDs for product linking
        darwin_row = conn.execute("SELECT id FROM shops WHERE base_url LIKE '%darwin%'").fetchone()
        maximum_row = conn.execute("SELECT id FROM shops WHERE base_url LIKE '%maximum%'").fetchone()
        shop_id_map = {
            "darwin.md": darwin_row["id"] if darwin_row else None,
            "maximum.md": maximum_row["id"] if maximum_row else None,
        }

        # Seed individual products
        for name, url, category, shop_key in _SEED_PRODUCTS:
            exists = conn.execute("SELECT id FROM products WHERE url = ?", (url,)).fetchone()
            if not exists:
                conn.execute(
                    "INSERT INTO products (name, url, category, shop_id) VALUES (?, ?, ?, ?)",
                    (name, url, category, shop_id_map.get(shop_key)),
                )
                logger.info("Seeded product '%s'", name)

    logger.info("DB seed complete")


# ---------------------------------------------------------------------------
# Shops
# ---------------------------------------------------------------------------

def add_shop(name: str, base_url: str, notes: str | None = None) -> int:
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO shops (name, base_url, notes) VALUES (?, ?, ?)",
            (name, base_url, notes),
        )
        logger.info("Added shop '%s'", name)
        return cur.lastrowid


def get_all_shops() -> list[sqlite3.Row]:
    with _connect() as conn:
        return conn.execute("SELECT * FROM shops ORDER BY date_added DESC").fetchall()


def get_shop(shop_id: int) -> sqlite3.Row | None:
    with _connect() as conn:
        return conn.execute("SELECT * FROM shops WHERE id = ?", (shop_id,)).fetchone()


def update_shop(shop_id: int, name: str, base_url: str, notes: str | None = None) -> None:
    with _connect() as conn:
        conn.execute(
            "UPDATE shops SET name = ?, base_url = ?, notes = ? WHERE id = ?",
            (name, base_url, notes, shop_id),
        )
    logger.info("Updated shop id=%s", shop_id)


def delete_shop(shop_id: int) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM shops WHERE id = ?", (shop_id,))
    logger.info("Deleted shop id=%s", shop_id)


def toggle_shop_active(shop_id: int) -> None:
    with _connect() as conn:
        conn.execute("UPDATE shops SET active = NOT active WHERE id = ?", (shop_id,))


# ---------------------------------------------------------------------------
# Extended Products CRUD
# ---------------------------------------------------------------------------

def get_all_products_with_latest_price() -> list[sqlite3.Row]:
    with _connect() as conn:
        return conn.execute("""
            SELECT p.*, COALESCE(s.name, '') AS shop_name,
                ph.price AS current_price,
                COALESCE(ph.currency, 'MDL') AS currency,
                ph.available,
                ph.timestamp AS last_checked
            FROM products p
            LEFT JOIN shops s ON s.id = p.shop_id
            LEFT JOIN price_history ph ON ph.id = (
                SELECT id FROM price_history
                WHERE product_id = p.id
                ORDER BY timestamp DESC LIMIT 1
            )
            ORDER BY p.name, s.name
        """).fetchall()


def get_all_products_with_shops() -> list[sqlite3.Row]:
    with _connect() as conn:
        return conn.execute("""
            SELECT p.*, COALESCE(s.name, '') AS shop_name
            FROM products p
            LEFT JOIN shops s ON s.id = p.shop_id
            ORDER BY p.date_added DESC
        """).fetchall()


def create_product(
    name: str,
    url: str,
    category: str | None = None,
    target_price: float | None = None,
    shop_id: int | None = None,
) -> int:
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO products (name, url, category, target_price, shop_id) VALUES (?, ?, ?, ?, ?)",
            (name, url, category, target_price, shop_id),
        )
        logger.info("Created product '%s' (id=%s)", name, cur.lastrowid)
        return cur.lastrowid


def update_product(
    product_id: int,
    name: str,
    url: str,
    category: str | None,
    target_price: float | None,
    shop_id: int | None,
) -> None:
    with _connect() as conn:
        conn.execute(
            """UPDATE products
               SET name = ?, url = ?, category = ?, target_price = ?, shop_id = ?
               WHERE id = ?""",
            (name, url, category, target_price, shop_id, product_id),
        )
    logger.info("Updated product id=%s", product_id)


def delete_product(product_id: int) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
    logger.info("Deleted product id=%s", product_id)


# ---------------------------------------------------------------------------
# Search results (paginated, sortable)
# ---------------------------------------------------------------------------

def get_search_results(
    sort: str = "name",
    direction: str = "asc",
    page: int = 1,
    size: int = 20,
) -> tuple[list, int]:
    _allowed = {
        "name": "p.name",
        "price": "ph.price",
        "available": "ph.available",
        "last_checked": "ph.timestamp",
    }
    sort_col = _allowed.get(sort, "p.name")
    sort_dir = "DESC" if direction == "desc" else "ASC"
    offset = (page - 1) * size

    _from = """
        FROM products p
        LEFT JOIN shops s ON s.id = p.shop_id
        LEFT JOIN price_history ph ON ph.id = (
            SELECT id FROM price_history
            WHERE product_id = p.id
            ORDER BY timestamp DESC LIMIT 1
        )
        LEFT JOIN price_history ph_prev ON ph_prev.id = (
            SELECT id FROM price_history
            WHERE product_id = p.id
            ORDER BY timestamp DESC LIMIT 1 OFFSET 1
        )
    """
    with _connect() as conn:
        total = conn.execute(f"SELECT COUNT(*) {_from}").fetchone()[0]
        rows = conn.execute(
            f"""SELECT
                p.id, p.name, p.url, p.category, p.target_price, p.date_added,
                COALESCE(s.name, '') AS shop_name,
                ph.price AS current_price,
                COALESCE(ph.currency, 'MDL') AS currency,
                ph.available,
                ph.timestamp AS last_checked,
                ph_prev.price AS prev_price
            {_from}
            ORDER BY {sort_col} {sort_dir} NULLS LAST
            LIMIT ? OFFSET ?""",
            (size, offset),
        ).fetchall()
    return list(rows), total
