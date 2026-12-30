"""Loads after the scripted story: ordinary business days, as many as you like.

There is no random number generator. Every choice is a hash of the load number and a label, so
load 25 is the same on every machine and does not depend on which loads were run before.
"""

from datetime import datetime, timedelta
from functools import cache
from hashlib import sha256

from .scenario import Delivery, Load, Row, clock, scripted_loads

CUSTOMERS = ("C001", "C002", "C003", "C005", "C006")
TIERS = ("Bronze", "Silver", "Gold")


def choose(load_number: int, label: str, options: int) -> int:
    """A repeatable choice from 0 to options - 1."""
    return int(sha256(f"{load_number}/{label}".encode()).hexdigest(), 16) % options


@cache
def load(number: int) -> Load:
    """Load number n, scripted or generated."""
    scripted = scripted_loads()
    return scripted[number - 1] if number <= len(scripted) else _generate(number)


def _generate(number: int) -> Load:
    order_id = f"O{1000 + number}"
    price_list = _price_list(number)
    lines = _order_lines(number, price_list)
    customer = CUSTOMERS[choose(number, "customer", len(CUSTOMERS))]
    ordered_at = clock(number) - timedelta(hours=12) + timedelta(minutes=choose(number, "minute", 600))
    return Load(
        number=number,
        title=f"Ordinary day {number}",
        story=f"{customer} orders {len(lines)} product{'s' if len(lines) > 1 else ''}. One price and one "
              "loyalty tier may change. Generated from the load number, so it is the same every time.",
        look_at=("Everything should succeed with nothing new to attend to.",),
        deliveries=(
            Delivery("shop", number, clock(number), *_declared({
                "product": _price_change(number),
                "sales_order": (_change("I", number * 100, ordered_at) | {
                    "order_id": order_id, "customer_id": customer, "order_status": "PLACED",
                    "ordered_at": _text(ordered_at)},),
                "order_line": tuple(
                    _change("I", number * 100 + i, ordered_at) | {
                        "order_id": order_id, "line_no": str(i), "sku": sku, "quantity": str(quantity),
                        "unit_price": price_list[sku]}
                    for i, (sku, quantity) in enumerate(lines, start=1)),
            })),
            Delivery("crm", number, clock(number), *_declared({"account": _accounts(number)})),
            Delivery("wms", number, clock(number), *_declared({
                "stock_item": _last_scripted("wms", "stock_item"),
                "stock_movement": _movements(number, lines, ordered_at),
            })),
        ),
        expect={
            "projects": dict.fromkeys(("silver", "gold_sales", "gold_inventory", "gold_trading"), "success"),
            "attention": ["new_column/crm/account/referral_code"],
        },
    )


def _last_scripted(unit: str, table: str) -> tuple[Row, ...]:
    return next(d.tables[table] for d in scripted_loads()[-1].deliveries if d.unit == unit)


def _opening_prices() -> dict[str, str]:
    changes = [row for load_ in scripted_loads() for d in load_.deliveries for row in d.tables.get("product", ())]
    return {row["sku"]: row["unit_price"] for row in changes}


def _products() -> dict[str, Row]:
    changes = [row for load_ in scripted_loads() for d in load_.deliveries for row in d.tables.get("product", ())]
    return {row["sku"]: row for row in changes}


def _new_price(number: int) -> tuple[str, str] | None:
    """Every third load or so, one product changes price by up to 5 dollars."""
    if choose(number, "price changes", 3):
        return None
    prices = _opening_prices()
    sku = sorted(prices)[choose(number, "price sku", len(prices))]
    return sku, f"{float(prices[sku]) + 1 + choose(number, 'price step', 5):.2f}"


def _price_list(number: int) -> dict[str, str]:
    first_generated = len(scripted_loads()) + 1
    changes = filter(None, (_new_price(n) for n in range(first_generated, number + 1)))
    return _opening_prices() | dict(changes)


def _price_change(number: int) -> tuple[Row, ...]:
    change = _new_price(number)
    if not change:
        return ()
    sku, price = change
    return (_change("U", number * 100, clock(number) - timedelta(hours=15)) | {
        "sku": sku, "product_name": _products()[sku]["product_name"], "category": _products()[sku]["category"],
        "unit_price": price},)


def _order_lines(number: int, price_list: dict[str, str]) -> tuple[tuple[str, int], ...]:
    skus = sorted(price_list)
    first = choose(number, "sku", len(skus))
    count = 1 + choose(number, "lines", 2)
    return tuple((skus[(first + i) % len(skus)], 1 + choose(number, f"quantity {i}", 2)) for i in range(count))


def _accounts(number: int) -> tuple[Row, ...]:
    """The CRM copy. One member's tier follows the load number."""
    accounts = _last_scripted("crm", "account")
    moved = choose(number, "account", len(accounts))
    tier = TIERS[choose(number, "tier", len(TIERS))]
    return tuple(row | {"loyalty_tier": tier} if i == moved else row for i, row in enumerate(accounts))


def _movements(number: int, lines: tuple[tuple[str, int], ...], ordered_at: datetime) -> tuple[Row, ...]:
    """The warehouse picks what was ordered and receives the same amount, so stock never runs out."""
    moves = [(kind, sku, quantity) for sku, quantity in lines for kind in ("RECEIPT", "PICK")]
    return tuple(
        {"movement_id": f"M{number:04d}-{i}", "item_code": sku.replace("-", " "), "movement_type": kind,
         "quantity": str(quantity), "moved_at": _text(ordered_at + timedelta(hours=1))}
        for i, (kind, sku, quantity) in enumerate(moves, start=1)
    )


def _declared(tables: dict[str, tuple[Row, ...]]) -> tuple[dict[str, tuple[Row, ...]], dict[str, int]]:
    delivered = {table: rows for table, rows in tables.items() if rows}
    return delivered, {table: len(rows) for table, rows in delivered.items()}


def _change(op: str, seq: int, changed_at: datetime) -> Row:
    return {"_op": op, "_source_seq": str(seq), "_changed_at": _text(changed_at)}


def _text(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%d %H:%M")
