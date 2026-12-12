"""Versioned CSV reads and request-local reporting windows for investigation tools."""
import os
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
import pandas as pd

_ROOT = Path(__file__).resolve().parents[1] / "data" / "raw"
_CACHE = {}
_window = ContextVar("reporting_window", default=None)


def require_demo_source():
    if os.getenv("LEDGERHEART_DATABASE_URL"):
        raise PermissionError("Demo records are isolated from company databases")


def data_version():
    require_demo_source()
    return tuple((_ROOT / name).stat().st_mtime_ns for name in
                 ("sales.csv", "returns.csv", "inventory.csv", "products.csv", "customers.csv"))


@contextmanager
def reporting_window(start, end):
    token = _window.set((str(start), str(end)))
    try:
        yield
    finally:
        _window.reset(token)


def current_window():
    return _window.get()


def _load_csv(filename, date_column=None):
    require_demo_source()
    path = _ROOT / filename
    stamp = path.stat().st_mtime_ns
    cached = _CACHE.get(filename)
    if cached is None or cached[0] != stamp:
        frame = pd.read_csv(path, parse_dates=[date_column] if date_column else None)
        if filename == "sales.csv":
            # Posted revenue and cost are authoritative at line-level paise precision.
            frame["profit"] = ((frame.revenue * 100).round() - (frame.cost * 100).round()) / 100
        cached = _CACHE[filename] = (stamp, frame)
    frame = cached[1]
    bounds = current_window()
    if bounds and date_column:
        return frame.loc[frame[date_column].between(*bounds)].copy()
    return frame


def get_sales_data():
    return _load_csv("sales.csv", "order_date")


def get_products_data():
    return _load_csv("products.csv")


def get_customers_data():
    return _load_csv("customers.csv")


def get_inventory_data():
    return _load_csv("inventory.csv", "date")


def get_returns_data():
    return _load_csv("returns.csv", "return_date")


def clear_cache():
    _CACHE.clear()
