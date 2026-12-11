import json
import sqlite3
from contextlib import closing
from pathlib import Path

from src.paths import DATABASE

PRODUCT_FIELDS = """
p.product_id, p.name, c.name AS category, p.description, p.specs,
p.price_cents, p.stock_quantity, p.status
"""
PRODUCT_JOIN = "FROM products p JOIN categories c ON c.category_id = p.category_id"


def _read_rows(sql: str, parameters: tuple = (), database: Path = DATABASE) -> list[dict]:
    with closing(sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.create_function("casefold", 1, str.casefold, deterministic=True)
        return [dict(row) for row in db.execute(sql, parameters)]


def find_products(
    name: str | None = None, product_id: int | None = None, category: str | None = None,
    min_cents: int | None = None, max_cents: int | None = None,
    available_only: bool = False, promoted_only: bool = False,
    database: Path = DATABASE,
) -> list[dict]:
    products = _read_rows(
        f"""SELECT {PRODUCT_FIELDS} {PRODUCT_JOIN}
        WHERE (? IS NULL OR p.product_id = ?)
          AND (? IS NULL OR instr(casefold(p.name), casefold(?)) > 0)
          AND (? IS NULL OR casefold(c.name) = casefold(?))
          AND (? IS NULL OR p.price_cents >= ?)
          AND (? IS NULL OR p.price_cents <= ?)
          AND (NOT ? OR (p.status = 'active' AND p.stock_quantity > 0))
          AND (NOT ? OR EXISTS (
              SELECT 1 FROM promotions pr WHERE pr.product_id = p.product_id AND pr.is_active = 1
          ))
        ORDER BY p.price_cents, p.product_id""",
        (product_id, product_id, name, name, category, category,
         min_cents, min_cents, max_cents, max_cents, available_only, promoted_only),
        database,
    )
    for product in products:
        product["specs"] = json.loads(product["specs"])
    return products


def active_promotions(product_id: int) -> list[dict]:
    return _read_rows(
        """SELECT description, discount_basis_points FROM promotions
        WHERE product_id = ? AND is_active = 1 ORDER BY discount_basis_points DESC, promotion_id""",
        (product_id,),
    )


def customer_orders(customer_id: int, order_id: int | None = None) -> list[dict]:
    orders = _read_rows(
        """SELECT o.order_id, o.status, o.order_date, o.tracking_code, o.estimated_delivery
        FROM orders o JOIN customers c ON c.customer_id = o.customer_id
        WHERE c.customer_id = ? AND (? IS NULL OR o.order_id = ?)
        ORDER BY o.order_date DESC, o.order_id DESC LIMIT 10""",
        (customer_id, order_id, order_id),
    )
    for order in orders:
        order["items"] = _read_rows(
            """SELECT p.name, i.quantity FROM order_items i
            JOIN products p ON p.product_id = i.product_id
            JOIN orders o ON o.order_id = i.order_id
            WHERE o.order_id = ? AND o.customer_id = ? ORDER BY p.name""",
            (order["order_id"], customer_id),
        )
    return orders
