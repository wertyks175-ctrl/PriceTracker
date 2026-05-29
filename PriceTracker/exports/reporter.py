"""Price history reporting: analytics + CSV/Excel export."""

from __future__ import annotations

import os
from datetime import datetime
from typing import Optional

import pandas as pd

import config
from db.database import get_all_products, get_price_history
from utils.logger import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _load_history(product_id: int) -> pd.DataFrame:
    rows = get_price_history(product_id, limit=10_000)
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame([dict(r) for r in rows])
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df.sort_values("timestamp", inplace=True)
    df.reset_index(drop=True, inplace=True)
    return df


def _stats(df: pd.DataFrame) -> dict:
    prices = df["price"].dropna()
    if prices.empty:
        return {}

    first_price = prices.iloc[0]
    last_price = prices.iloc[-1]
    change_pct = ((last_price - first_price) / first_price * 100) if first_price else None

    if change_pct is None or abs(change_pct) < 0.01:
        trend = "stable"
    elif change_pct > 0:
        trend = "up"
    else:
        trend = "down"

    return {
        "min_price": prices.min(),
        "max_price": prices.max(),
        "avg_price": round(prices.mean(), 2),
        "first_price": first_price,
        "last_price": last_price,
        "change_pct": round(change_pct, 2) if change_pct is not None else None,
        "trend": trend,
        "record_count": len(df),
        "currency": df["currency"].iloc[-1] if "currency" in df.columns else "MDL",
    }


def _export_dir() -> str:
    path = config.EXPORT_DIR
    os.makedirs(path, exist_ok=True)
    return path


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def generate_report(product_id: Optional[int] = None) -> list[dict]:
    """Return a summary report for one product or all products.

    Each dict has product metadata + computed stats.
    """
    products = get_all_products()
    if product_id is not None:
        products = [p for p in products if p["id"] == product_id]

    results = []
    for product in products:
        pid = product["id"]
        df = _load_history(pid)
        stats = _stats(df) if not df.empty else {}
        entry = {
            "product_id": pid,
            "name": product["name"],
            "url": product["url"],
            "category": product["category"],
            **stats,
        }
        results.append(entry)
        logger.debug(
            "Report for '%s': %s",
            product["name"],
            {k: v for k, v in stats.items() if k != "record_count"},
        )

    return results


def export_csv(product_id: Optional[int] = None) -> str:
    """Export full price history to CSV. Returns the output file path."""
    products = get_all_products()
    if product_id is not None:
        products = [p for p in products if p["id"] == product_id]

    frames = []
    for product in products:
        df = _load_history(product["id"])
        if df.empty:
            continue
        df.insert(0, "product_name", product["name"])
        df.insert(1, "product_url", product["url"])
        frames.append(df)

    if not frames:
        logger.warning("No price data found — CSV not written.")
        return ""

    combined = pd.concat(frames, ignore_index=True)
    suffix = f"product_{product_id}" if product_id else "all"
    filename = f"price_history_{suffix}_{_timestamp()}.csv"
    path = os.path.join(_export_dir(), filename)
    combined.to_csv(path, index=False)
    logger.info("CSV exported → %s (%d rows)", path, len(combined))
    return path


def export_excel(product_id: Optional[int] = None) -> str:
    """Export price history + summary sheet to Excel. Returns the output file path."""
    products = get_all_products()
    if product_id is not None:
        products = [p for p in products if p["id"] == product_id]

    suffix = f"product_{product_id}" if product_id else "all"
    filename = f"price_report_{suffix}_{_timestamp()}.xlsx"
    path = os.path.join(_export_dir(), filename)

    summary_rows = []
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        for product in products:
            df = _load_history(product["id"])
            if df.empty:
                continue

            stats = _stats(df)
            summary_rows.append({"product_id": product["id"], "name": product["name"], **stats})

            sheet_name = _safe_sheet_name(product["name"])
            df.to_excel(writer, sheet_name=sheet_name, index=False)

        if summary_rows:
            pd.DataFrame(summary_rows).to_excel(writer, sheet_name="Summary", index=False)

    if not summary_rows:
        logger.warning("No price data found — Excel not written.")
        return ""

    logger.info("Excel exported → %s (%d products)", path, len(summary_rows))
    return path


# ---------------------------------------------------------------------------
# Utils
# ---------------------------------------------------------------------------

def _timestamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def _safe_sheet_name(name: str) -> str:
    """Excel sheet names: max 31 chars, no special chars."""
    cleaned = "".join(c for c in name if c not in r'\/:*?[]')
    return cleaned[:31]
