import asyncio
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from playwright.async_api import Browser, BrowserContext, Page, async_playwright

import config
from utils.logger import get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def new_context() -> AsyncGenerator[BrowserContext, None]:
    """Yield a fresh browser context; closes browser on exit."""
    async with async_playwright() as pw:
        browser: Browser = await pw.chromium.launch(headless=config.BROWSER_HEADLESS)
        context: BrowserContext = await browser.new_context(
            locale="ro-MD",
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
        )
        try:
            yield context
        finally:
            await browser.close()


async def fetch_page_html(url: str, *, wait_selector: str | None = None) -> str:
    """
    Navigate to *url*, wait for JS to settle, and return the full rendered HTML.

    Args:
        url: Page to load.
        wait_selector: Optional CSS selector to wait for before grabbing HTML.
                       Falls back to networkidle if omitted.
    """
    async with new_context() as ctx:
        page: Page = await ctx.new_page()
        try:
            logger.debug("Fetching %s", url)
            await page.goto(url, timeout=config.REQUEST_TIMEOUT_MS, wait_until="networkidle")

            if wait_selector:
                # state='attached' = element in DOM; doesn't require CSS visibility
                await page.wait_for_selector(
                    wait_selector, timeout=config.REQUEST_TIMEOUT_MS, state="attached"
                )

            html = await page.content()
            logger.debug("Fetched %d bytes from %s", len(html), url)
            return html
        except Exception as exc:
            logger.error("Failed to fetch %s: %s", url, exc)
            raise
        finally:
            await page.close()


async def fetch_with_retry(url: str, *, wait_selector: str | None = None) -> str:
    last_exc: Exception | None = None
    for attempt in range(1, config.MAX_RETRIES + 1):
        try:
            return await fetch_page_html(url, wait_selector=wait_selector)
        except Exception as exc:
            last_exc = exc
            logger.warning("Attempt %d/%d failed for %s: %s", attempt, config.MAX_RETRIES, url, exc)
            if attempt < config.MAX_RETRIES:
                await asyncio.sleep(2 ** attempt)
    raise RuntimeError(f"All {config.MAX_RETRIES} attempts failed for {url}") from last_exc
