"""
Scrape runner — ties browser, parser, and DB together.

Usage:
    asyncio.run(scrape_product(product_id, url))
    asyncio.run(scrape_all())

Debug mode:
    Set DEBUG_HTML_DUMP=true in .env to save rendered HTML to logs/html_dumps/.
    Use the dumps to inspect and refine CSS selectors in scraper/sites.py.
"""

import asyncio
import os
from datetime import datetime

import config
from db import database as db
from scraper.browser import fetch_with_retry
from scraper.parser import parse_product_page
from scraper.sites import get_profile
from telegram_bot.notifier import run_alert_checks
from utils.logger import get_logger

logger = get_logger(__name__)

_DEBUG_DUMP = os.getenv("DEBUG_HTML_DUMP", "false").lower() == "true"


async def scrape_product(product_id: int, url: str) -> bool:
    """
    Fetch *url*, parse product data, persist a price record.
    Returns True on success, False on failure.
    """
    profile = get_profile(url)
    if not profile:
        logger.error("No site profile for URL: %s", url)
        return False

    try:
        html = await fetch_with_retry(url, wait_selector=profile.wait_selector)
    except Exception as exc:
        logger.error("Fetch failed for product_id=%s url=%s: %s", product_id, url, exc)
        return False

    if _DEBUG_DUMP:
        _save_html_dump(url, html)

    data = parse_product_page(html, profile, url=url)

    db.insert_price(
        product_id=product_id,
        price=data.price,
        currency=data.currency,
        available=data.available,
    )

    logger.info(
        "product_id=%s | price=%s %s | available=%s | name=%r",
        product_id,
        data.price,
        data.currency,
        data.available,
        data.name,
    )

    product = db.get_product(product_id)
    await run_alert_checks(
        product_id=product_id,
        product_name=product["name"] if product else data.name or url,
        product_url=url,
        current_price=data.price,
        current_available=data.available,
        currency=data.currency,
    )

    return True


async def scrape_all() -> None:
    """Scrape every tracked product sequentially (safe for single-IP use)."""
    products = db.get_all_products()
    if not products:
        logger.info("No products tracked yet. Add products via db.upsert_product().")
        return

    logger.info("Starting scrape cycle — %d product(s)", len(products))
    start = datetime.now()
    ok = fail = 0

    for product in products:
        success = await scrape_product(product["id"], product["url"])
        if success:
            ok += 1
        else:
            fail += 1

    elapsed = (datetime.now() - start).total_seconds()
    logger.info("Scrape cycle done in %.1fs — ok=%d fail=%d", elapsed, ok, fail)


# ---------------------------------------------------------------------------
# Debug helper
# ---------------------------------------------------------------------------

def _save_html_dump(url: str, html: str) -> None:
    dump_dir = os.path.join(config.LOG_DIR, "html_dumps")
    os.makedirs(dump_dir, exist_ok=True)
    slug = url.replace("https://", "").replace("http://", "").replace("/", "_")[:80]
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(dump_dir, f"{ts}_{slug}.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    logger.debug("HTML dump saved → %s", path)
