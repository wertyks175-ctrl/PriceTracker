"""
Site profiles for each supported store.

Each profile defines CSS selectors used by parser.py to extract product data.
Selectors were confirmed via HTML dumps on 2026-05-24.

Profile fields
--------------
wait_selector   : CSS selector Playwright waits for (state='attached') before
                  grabbing HTML; None = wait for networkidle only
sel_name        : CSS selector for the product title
sel_price       : CSS selector for the current/sale price
sel_price_old   : CSS selector for the original (crossed-out) price
sel_available   : CSS selector for in-stock indicator; None = use "Nu este în
                  stoc" text fallback in parser.py
currency        : ISO 4217 code
"""

from dataclasses import dataclass, field


@dataclass
class SiteProfile:
    name: str
    wait_selector: str | None
    sel_name: str
    sel_price: str
    sel_price_old: str | None
    sel_available: str | None
    currency: str = "MDL"
    extra_headers: dict[str, str] = field(default_factory=dict)


PROFILES: dict[str, SiteProfile] = {
    # ------------------------------------------------------------------
    # maximum.md  (product detail pages: /ro/<id>/)
    # Name:      h1
    # Price:     div.current-price  e.g. "7799lei"
    # Old price: div.product__item__price-old  (only on discounted items)
    # Available: a.js-scrocll-totab exists when product is orderable
    #            Using explicit sel_available disables the broad text fallback
    #            that incorrectly fires on per-store "Nu este în stoc" spans.
    # ------------------------------------------------------------------
    "maximum.md": SiteProfile(
        name="maximum.md",
        wait_selector="div.current-price",
        sel_name="h1",
        sel_price="div.current-price",
        sel_price_old="div.product__item__price-old",
        sel_available="a.js-scrocll-totab",
        currency="MDL",
    ),

    # ------------------------------------------------------------------
    # darwin.md
    # Card:  div.product-card
    # Name:  a[class*='stretched-link']  (product title + specs in link text)
    # Price: div.price-new  e.g. "26 799 lei"
    # Old:   div.price-old  e.g. "27 499 lei"
    # ------------------------------------------------------------------
    "darwin.md": SiteProfile(
        name="darwin.md",
        wait_selector="div.product-card",
        sel_name="a[class*='stretched-link'], h1",
        sel_price="div.price-new",
        sel_price_old="div.price-old",
        sel_available=None,
        currency="MDL",
    ),
}


def get_profile(url: str) -> SiteProfile | None:
    """Return the profile whose key appears in *url*, or None."""
    for key, profile in PROFILES.items():
        if key in url:
            return profile
    return None
