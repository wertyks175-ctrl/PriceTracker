"""
BeautifulSoup-based extraction logic.

parse_product_page() is the main entry point. It tries each selector in the
profile in order and returns whatever it can find. Partial results are fine —
the caller decides whether to persist them.
"""

import re
from dataclasses import dataclass

from bs4 import BeautifulSoup

from scraper.sites import SiteProfile
from utils.logger import get_logger

logger = get_logger(__name__)

_PRICE_RE = re.compile(r"[\d\s.,]+")
_WHITESPACE_RE = re.compile(r"\s+")


@dataclass
class ProductData:
    name: str | None = None
    price: float | None = None
    price_old: float | None = None
    currency: str = "MDL"
    available: bool = True
    raw_price: str | None = None   # kept for debugging


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def parse_product_page(html: str, profile: SiteProfile, url: str = "") -> ProductData:
    soup = BeautifulSoup(html, "html.parser")
    data = ProductData(currency=profile.currency)

    data.name = _extract_text(soup, profile.sel_name)
    raw_price = _extract_text(soup, profile.sel_price)
    data.raw_price = raw_price
    data.price = _parse_price(raw_price)

    if profile.sel_price_old:
        data.price_old = _parse_price(_extract_text(soup, profile.sel_price_old))

    if profile.sel_available:
        data.available = _extract_text(soup, profile.sel_available) is not None
    else:
        data.available = True
        # Fallback only when no explicit selector — broad text search fires incorrectly
        # on sites that show per-store "Nu este în stoc" on in-stock product pages.
        if "nu este în stoc" in html.lower() or "nu este in stoc" in html.lower():
            data.available = False

    if data.name:
        logger.debug("[%s] name=%r price=%s available=%s", url, data.name, data.price, data.available)
    else:
        logger.warning("[%s] could not extract product name — selector may need updating", url)

    return data


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _extract_text(soup: BeautifulSoup, selector: str) -> str | None:
    """Try comma-separated selectors in order; return first non-empty text."""
    for sel in [s.strip() for s in selector.split(",")]:
        el = soup.select_one(sel)
        if el:
            text = _WHITESPACE_RE.sub(" ", el.get_text(separator=" ")).strip()
            if text:
                return text
    return None


def _parse_price(raw: str | None) -> float | None:
    """
    Convert e.g. '3 499 lei' / '3,499.00 MDL' / '3499' → 3499.0
    Handles spaces as thousands separators (common in RO/MD).
    """
    if not raw:
        return None
    # Strip non-numeric except dot and comma
    m = _PRICE_RE.search(raw)
    if not m:
        return None
    digits = m.group().strip()
    # Remove spaces used as thousand separators
    digits = digits.replace(" ", "")
    # Normalise comma → dot if it looks like a decimal comma
    if digits.count(",") == 1 and digits.count(".") == 0:
        digits = digits.replace(",", ".")
    else:
        digits = digits.replace(",", "")
    try:
        return float(digits)
    except ValueError:
        logger.debug("Could not parse price from %r", raw)
        return None
