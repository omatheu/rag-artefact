import json
import sqlite3
import warnings
from contextlib import closing
from datetime import date
from decimal import Decimal
from pathlib import Path

import pandas as pd

from src.paths import DATA

# Definitions follow the CSV column order. Money is stored as integer cents.
COLUMNS = {
    "categories": ("category_id", "name", "description"),
    "customers": ("customer_id", "name", "phone", "email", "city"),
    "products": (
        "product_id", "price_brl", "name", "category_id", "description",
        "stock_quantity", "status", "specs", "created_at",
    ),
    "orders": (
        "order_id", "customer_id", "order_date", "status", "total_brl",
        "payment_method", "tracking_code", "estimated_delivery", "notes",
    ),
    "order_items": ("order_id", "quantity", "product_id"),
    "promotions": ("promotion_id", "product_id", "discount_percent", "description", "is_active"),
}
OPTIONAL = {"tracking_code", "estimated_delivery", "notes"}
SCHEMA = """
CREATE TABLE categories (
    category_id INTEGER PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL
) STRICT;
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY, name TEXT NOT NULL, phone TEXT NOT NULL,
    email TEXT NOT NULL, city TEXT NOT NULL
) STRICT;
CREATE TABLE products (
    product_id INTEGER PRIMARY KEY, price_cents INTEGER NOT NULL CHECK(price_cents >= 0),
    name TEXT NOT NULL, category_id INTEGER NOT NULL REFERENCES categories,
    description TEXT NOT NULL, stock_quantity INTEGER NOT NULL CHECK(stock_quantity >= 0),
    status TEXT NOT NULL CHECK(status IN ('active', 'discontinued', 'coming_soon')),
    specs TEXT NOT NULL CHECK(json_valid(specs)), created_at TEXT NOT NULL
) STRICT;
CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL REFERENCES customers,
    order_date TEXT NOT NULL, status TEXT NOT NULL,
    total_cents INTEGER NOT NULL CHECK(total_cents >= 0), payment_method TEXT NOT NULL,
    tracking_code TEXT, estimated_delivery TEXT, notes TEXT
) STRICT;
CREATE TABLE order_items (
    order_id INTEGER NOT NULL REFERENCES orders, quantity INTEGER NOT NULL CHECK(quantity > 0),
    product_id INTEGER NOT NULL REFERENCES products, PRIMARY KEY(order_id, product_id)
) STRICT;
CREATE TABLE promotions (
    promotion_id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL REFERENCES products,
    discount_basis_points INTEGER NOT NULL CHECK(discount_basis_points BETWEEN 0 AND 10000),
    description TEXT NOT NULL, is_active INTEGER NOT NULL CHECK(is_active IN (0, 1))
) STRICT;
"""


def csv_path(table: str) -> Path:
    return DATA / f"desafio_tecnico_ai_eng - {table}.csv"


def normalize_value(column: str, value: str) -> str | int | None:
    if not value.strip():
        if column in OPTIONAL:
            return None
        raise ValueError(f"campo obrigatório vazio ({column})")
    if column.endswith("_id") or column in {"quantity", "stock_quantity", "is_active"}:
        number = int(value)
        if column.endswith("_id") and number <= 0:
            raise ValueError(f"identificador inválido ({column})")
        return number
    if column.endswith("_brl") or column == "discount_percent":
        scaled = Decimal(value) * 100
        if not scaled.is_finite() or scaled != scaled.to_integral_value() or scaled < 0:
            raise ValueError(f"valor numérico inválido ({column})")
        return int(scaled)
    if column.endswith("_date") or column in {"created_at", "estimated_delivery"}:
        return date.fromisoformat(value).isoformat()
    if column == "specs" and not isinstance(json.loads(value), dict):
        raise ValueError("specs deve conter um objeto JSON")
    return value


def load_csvs(destination: Path) -> dict[str, int]:
    """Load into a fresh staging database, rolling back all rows on failure."""
    counts = {}
    with closing(sqlite3.connect(destination)) as db:
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript(SCHEMA)
        with db:
            for table, columns in COLUMNS.items():
                with warnings.catch_warnings():
                    warnings.simplefilter("error", pd.errors.ParserWarning)
                    frame = pd.read_csv(
                        csv_path(table), dtype=str, keep_default_na=False, index_col=False,
                        on_bad_lines="error", encoding="utf-8-sig",
                    )
                if tuple(frame.columns) != columns:
                    raise ValueError(f"cabeçalho inesperado em {table}")
                placeholders = ", ".join("?" for _ in columns)
                for number, row in enumerate(frame.itertuples(index=False, name=None), start=2):
                    try:
                        values = [normalize_value(column, value) for column, value in zip(columns, row)]
                        db.execute(f"INSERT INTO {table} VALUES ({placeholders})", values)
                    except (ValueError, ArithmeticError, sqlite3.IntegrityError) as error:
                        raise ValueError(f"{table}, registro {number}: {error}") from error
                counts[table] = len(frame)
    return counts
