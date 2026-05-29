"""
Periodic scraper scheduler.

Runs scrape_all() on the configured interval and blocks until SIGINT / SIGTERM.

Usage:
    python scheduler.py
"""

import asyncio
import signal
import sys

import schedule

import config
from scraper.runner import scrape_all
from utils.logger import get_logger

logger = get_logger(__name__)

_stop = False


def _handle_signal(sig, _frame) -> None:
    global _stop
    logger.info("Received signal %s — shutting down after current cycle", sig)
    _stop = True


def _run_scrape_cycle() -> None:
    logger.info("Scheduled scrape cycle starting")
    asyncio.run(scrape_all())


def main() -> None:
    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    interval = config.DEFAULT_SCRAPE_INTERVAL_MINUTES
    logger.info("Scheduler started — interval: every %d minute(s)", interval)

    schedule.every(interval).minutes.do(_run_scrape_cycle)

    # Run immediately on startup
    _run_scrape_cycle()

    while not _stop:
        schedule.run_pending()
        # Sleep in short increments so SIGINT is handled promptly
        import time
        time.sleep(5)

    logger.info("Scheduler stopped")
    sys.exit(0)


if __name__ == "__main__":
    main()
