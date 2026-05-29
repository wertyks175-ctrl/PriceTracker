"""Telegram notification sender and alert checker."""

from __future__ import annotations

import asyncio
from datetime import datetime

from telegram import Bot
from telegram.error import TelegramError

import config
from db import database as db
from utils.logger import get_logger

logger = get_logger(__name__)

_MAX_RETRIES = 2
_RETRY_DELAY_S = 3


# ---------------------------------------------------------------------------
# Low-level send
# ---------------------------------------------------------------------------

async def _send(text: str) -> bool:
    """Send an HTML-formatted message to the configured chat. Returns True on success."""
    if not config.TELEGRAM_BOT_TOKEN or not config.TELEGRAM_CHAT_ID:
        logger.warning("Telegram not configured — set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in .env")
        return False

    bot = Bot(token=config.TELEGRAM_BOT_TOKEN)
    for attempt in range(1, _MAX_RETRIES + 1):
        try:
            await bot.send_message(
                chat_id=config.TELEGRAM_CHAT_ID,
                text=text,
                parse_mode="HTML",
                disable_web_page_preview=True,
            )
            return True
        except TelegramError as exc:
            logger.error("Telegram send failed (attempt %d/%d): %s", attempt, _MAX_RETRIES, exc)
            if attempt < _MAX_RETRIES:
                await asyncio.sleep(_RETRY_DELAY_S)
    return False


# ---------------------------------------------------------------------------
# Notification formatters
# ---------------------------------------------------------------------------

def _fmt_price(price: float | None, currency: str) -> str:
    if price is None:
        return "N/A"
    return f"{price:,.0f} {currency}".replace(",", " ")


async def notify_price_alert(
    product_name: str,
    product_url: str,
    target_price: float,
    current_price: float,
    currency: str,
    prev_price: float | None,
) -> bool:
    change_str = ""
    if prev_price and prev_price != current_price:
        pct = (current_price - prev_price) / prev_price * 100
        arrow = "↓" if pct < 0 else "↑"
        change_str = f"  {arrow} {abs(pct):.1f}% from {_fmt_price(prev_price, currency)}\n"

    text = (
        f"🔔 <b>Price alert triggered!</b>\n\n"
        f"<b>{product_name}</b>\n"
        f"Current price:  <b>{_fmt_price(current_price, currency)}</b>\n"
        f"{change_str}"
        f"Your target:    {_fmt_price(target_price, currency)}\n\n"
        f'<a href="{product_url}">View product</a>\n'
        f"<i>{datetime.now().strftime('%Y-%m-%d %H:%M')}</i>"
    )
    return await _send(text)


async def notify_back_in_stock(
    product_name: str,
    product_url: str,
    current_price: float | None,
    currency: str,
) -> bool:
    price_line = f"Current price: <b>{_fmt_price(current_price, currency)}</b>\n" if current_price else ""
    text = (
        f"✅ <b>Back in stock!</b>\n\n"
        f"<b>{product_name}</b>\n"
        f"{price_line}"
        f'\n<a href="{product_url}">View product</a>\n'
        f"<i>{datetime.now().strftime('%Y-%m-%d %H:%M')}</i>"
    )
    return await _send(text)


# ---------------------------------------------------------------------------
# Alert checker — called after each successful scrape
# ---------------------------------------------------------------------------

async def run_alert_checks(
    product_id: int,
    product_name: str,
    product_url: str,
    current_price: float | None,
    current_available: bool,
    currency: str,
) -> None:
    """Fire any pending Telegram notifications for a freshly scraped product."""
    _check_price_alerts(product_id, product_name, product_url, current_price, currency)
    await _check_back_in_stock(product_id, product_name, product_url, current_price, current_available, currency)


def _check_price_alerts(
    product_id: int,
    product_name: str,
    product_url: str,
    current_price: float | None,
    currency: str,
) -> None:
    if current_price is None:
        return

    active_alerts = [a for a in db.get_active_alerts() if a["product_id"] == product_id]
    if not active_alerts:
        return

    prev_row = _get_prev_price(product_id)
    prev_price = prev_row["price"] if prev_row else None

    for alert in active_alerts:
        if current_price <= alert["target_price"]:
            logger.info(
                "Price alert triggered: product_id=%s price=%.0f target=%.0f",
                product_id, current_price, alert["target_price"],
            )
            # Fire and forget — we're inside an async context from the caller
            asyncio.ensure_future(
                notify_price_alert(
                    product_name, product_url,
                    alert["target_price"], current_price, currency, prev_price,
                )
            )
            db.mark_alert_triggered(alert["id"])


async def _check_back_in_stock(
    product_id: int,
    product_name: str,
    product_url: str,
    current_price: float | None,
    current_available: bool,
    currency: str,
) -> None:
    if not current_available:
        return

    prev_row = _get_prev_price(product_id)
    if prev_row is None:
        return  # no previous record to compare

    prev_available = bool(prev_row["available"])
    if not prev_available:
        logger.info("Back-in-stock detected: product_id=%s", product_id)
        await notify_back_in_stock(product_name, product_url, current_price, currency)


def _get_prev_price(product_id: int):
    """Return the second-most-recent price_history row (the one before the latest insert)."""
    rows = db.get_price_history(product_id, limit=2)
    # rows[0] = just inserted, rows[1] = previous (if exists)
    return rows[1] if len(rows) >= 2 else None


# ---------------------------------------------------------------------------
# Manual notifications (triggered from the web dashboard)
# ---------------------------------------------------------------------------

async def notify_manual_product(product_id: int) -> bool:
    product = db.get_product(product_id)
    if not product:
        return False
    latest = db.get_latest_price(product_id)
    if latest:
        price_str = _fmt_price(latest["price"], latest["currency"])
        status = "In stock" if latest["available"] else "Out of stock"
        checked = latest["timestamp"]
    else:
        price_str = "No data yet"
        status = "Unknown"
        checked = datetime.now().strftime("%Y-%m-%d %H:%M")

    text = (
        f"<b>Price check</b>\n\n"
        f"<b>{product['name']}</b>\n"
        f"Price: <b>{price_str}</b>\n"
        f"Status: {status}\n"
        f"Last checked: <i>{checked}</i>\n\n"
        f'<a href="{product["url"]}">View product</a>'
    )
    return await _send(text)


async def notify_all_products() -> int:
    """Send a manual notification for every tracked product. Returns success count."""
    products = db.get_all_products()
    results = await asyncio.gather(
        *[notify_manual_product(p["id"]) for p in products],
        return_exceptions=True,
    )
    return sum(1 for r in results if r is True)
