"""Flask web dashboard for Price Tracker."""
import sys
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import asyncio
import threading
from urllib.parse import urlparse

from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, abort

import config
from db import database as db
from telegram_bot.notifier import notify_manual_product, notify_all_products
from scraper.runner import scrape_all
from utils.logger import get_logger

logger = get_logger(__name__)

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "price-tracker-local-dev")


@app.template_filter("domain")
def domain_filter(url: str) -> str:
    try:
        return urlparse(url).netloc or url
    except Exception:
        return url


def _run_async(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ---------------------------------------------------------------------------
# Shops
# ---------------------------------------------------------------------------

@app.route("/shops")
def shops():
    return render_template("shops.html", shops=db.get_all_shops(), active_tab="shops")


@app.route("/shops/add", methods=["POST"])
def shops_add():
    name = request.form.get("name", "").strip()
    base_url = request.form.get("base_url", "").strip()
    notes = request.form.get("notes", "").strip() or None
    if not name or not base_url:
        flash("Name and Base URL are required.", "danger")
        return redirect(url_for("shops"))
    try:
        db.add_shop(name, base_url, notes)
        flash(f'Shop "{name}" saved.', "success")
    except Exception as exc:
        flash(f"Error: {exc}", "danger")
    return redirect(url_for("shops"))


@app.route("/shops/<int:shop_id>/edit", methods=["POST"])
def shops_edit(shop_id):
    name = request.form.get("name", "").strip()
    base_url = request.form.get("base_url", "").strip()
    notes = request.form.get("notes", "").strip() or None
    if not name or not base_url:
        flash("Name and Base URL are required.", "danger")
        return redirect(url_for("shops"))
    try:
        db.update_shop(shop_id, name, base_url, notes)
        flash(f'Shop "{name}" updated.', "success")
    except Exception as exc:
        flash(f"Error: {exc}", "danger")
    return redirect(url_for("shops"))


@app.route("/shops/<int:shop_id>/delete", methods=["POST"])
def shops_delete(shop_id):
    try:
        shop = db.get_shop(shop_id)
        db.delete_shop(shop_id)
        flash(f'Shop "{shop["name"]}" deleted.', "success")
    except Exception as exc:
        flash(f"Error: {exc}", "danger")
    return redirect(url_for("shops"))


@app.route("/shops/<int:shop_id>/toggle", methods=["POST"])
def shops_toggle(shop_id):
    try:
        db.toggle_shop_active(shop_id)
        flash("Shop status updated.", "success")
    except Exception as exc:
        flash(f"Error: {exc}", "danger")
    return redirect(url_for("shops"))


# ---------------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------------

@app.route("/products")
def products():
    raw = [dict(p) for p in db.get_all_products_with_shops()]
    groups: dict[str, list] = {}
    for p in raw:
        groups.setdefault(p["name"], []).append(p)

    grouped = [
        {"name": name, "members": members}
        for name, members in sorted(groups.items())
    ]

    return render_template(
        "products.html",
        grouped_products=grouped,
        shops=db.get_all_shops(),
        active_tab="products",
    )


@app.route("/products/add", methods=["POST"])
def products_add():
    name = request.form.get("name", "").strip()
    url = request.form.get("url", "").strip()
    category = request.form.get("category", "").strip() or None
    si_str = request.form.get("shop_id", "").strip()
    if not name or not url:
        flash("Name and URL are required.", "danger")
        return redirect(url_for("products"))
    try:
        shop_id = int(si_str) if si_str else None
        db.create_product(name, url, category, None, shop_id)
        flash(f'Product "{name}" added.', "success")
    except Exception as exc:
        flash(f"Error: {exc}", "danger")
    return redirect(url_for("products"))


@app.route("/products/<int:product_id>/edit", methods=["POST"])
def products_edit(product_id):
    name = request.form.get("name", "").strip()
    url = request.form.get("url", "").strip()
    category = request.form.get("category", "").strip() or None
    si_str = request.form.get("shop_id", "").strip()
    if not name or not url:
        flash("Name and URL are required.", "danger")
        return redirect(url_for("products"))
    try:
        shop_id = int(si_str) if si_str else None
        db.update_product(product_id, name, url, category, None, shop_id)
        flash(f'Product "{name}" updated.', "success")
    except Exception as exc:
        flash(f"Error: {exc}", "danger")
    return redirect(url_for("products"))


@app.route("/products/<int:product_id>/delete", methods=["POST"])
def products_delete(product_id):
    try:
        product = db.get_product(product_id)
        db.delete_product(product_id)
        flash(f'Product "{product["name"]}" deleted.', "success")
    except Exception as exc:
        flash(f"Error: {exc}", "danger")
    return redirect(url_for("products"))


# ---------------------------------------------------------------------------
# Search / Dashboard
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return redirect(url_for("search"))


@app.route("/search")
def search():
    sort = request.args.get("sort", "name")
    direction = request.args.get("dir", "asc")
    try:
        page = max(1, int(request.args.get("page", 1)))
    except ValueError:
        page = 1
    try:
        size = int(request.args.get("size", 20))
        if size not in (20, 50, 100):
            size = 20
    except ValueError:
        size = 20

    rows, total = db.get_search_results(sort, direction, page, size)
    total_pages = max(1, (total + size - 1) // size)

    return render_template(
        "search.html",
        rows=rows,
        total=total,
        total_pages=total_pages,
        page=page,
        size=size,
        sort=sort,
        direction=direction,
        active_tab="search",
    )


@app.route("/search/notify/<int:product_id>", methods=["POST"])
def search_notify(product_id):
    try:
        ok = _run_async(notify_manual_product(product_id))
        flash(
            "Notification sent." if ok else "Failed to send — check Telegram config.",
            "success" if ok else "warning",
        )
    except Exception as exc:
        flash(f"Error: {exc}", "danger")
    return redirect(url_for("search", **request.args.to_dict()))


@app.route("/search/notify-all", methods=["POST"])
def search_notify_all():
    try:
        count = _run_async(notify_all_products())
        flash(f"Sent {count} notification(s).", "success")
    except Exception as exc:
        flash(f"Error: {exc}", "danger")
    return redirect(url_for("search"))


_scrape_lock = threading.Lock()
_scrape_running = False


@app.route("/search/run-scrape", methods=["POST"])
def search_run_scrape():
    global _scrape_running
    with _scrape_lock:
        if _scrape_running:
            flash("Scrape already in progress.", "info")
            return redirect(url_for("search"))
        _scrape_running = True

    def _run():
        global _scrape_running
        try:
            asyncio.run(scrape_all())
        except Exception as exc:
            logger.error("Background scrape error: %s", exc)
        finally:
            _scrape_running = False

    threading.Thread(target=_run, daemon=True).start()
    flash("Scrape started in the background.", "info")
    return redirect(url_for("search"))


@app.route("/search/history/<int:product_id>")
def search_history(product_id):
    product = db.get_product(product_id)
    if not product:
        abort(404)
    history = db.get_price_history(product_id, limit=100)
    return jsonify({
        "product": {"name": product["name"], "url": product["url"]},
        "history": [
            {
                "timestamp": row["timestamp"],
                "price": row["price"],
                "available": bool(row["available"]),
                "currency": row["currency"],
            }
            for row in reversed(list(history))
        ],
    })


# ---------------------------------------------------------------------------
# Error handlers
# ---------------------------------------------------------------------------

@app.errorhandler(404)
def not_found(e):
    return render_template("404.html"), 404


@app.errorhandler(500)
def server_error(e):
    return render_template("500.html", error=str(e)), 500


if __name__ == "__main__":
    db.init_db()
    db.migrate_db()
    db.seed_db()
    app.run(debug=True, port=5000, use_reloader=False)
