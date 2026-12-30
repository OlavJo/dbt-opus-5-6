"""Small examples for the tests. Each test changes only what it is about."""

from datetime import datetime, timedelta

from dbt_framework.core.interface import Interface, PublishedColumn, PublishedModel
from dbt_framework.core.model import Batch, BatchVerdict, PlatformState, Project, SourceTable, SourceUnit, TableDelivery

DAY_ONE = datetime(2026, 3, 2, 22, 0)

ACCOUNT = SourceTable("crm", "account", "full_copy", ("account_no",), ("account_no", "email"))
CRM = SourceUnit("crm", "Legacy CRM.", "Membership team", "DEMO_LEGACY_CRM", "DBO", 24, (ACCOUNT,))


def delivery(rows: int = 10, **changes: object) -> TableDelivery:
    values = {"table": "account", "load_status": "COMPLETE", "declared_rows": rows, "landed_rows": rows,
              "landed_columns": ACCOUNT.columns} | changes
    return TableDelivery(**values)


def batch(seq: int, *deliveries: TableDelivery) -> Batch:
    return Batch("crm", seq, DAY_ONE + timedelta(days=seq - 1), deliveries or (delivery(),))


def verdict(unit: str, seq: int, state: str) -> BatchVerdict:
    return BatchVerdict(unit, seq, DAY_ONE + timedelta(days=seq - 1), state)


def project(name: str, *reads_from: str, layer: str = "gold") -> Project:
    return Project(name, layer, name.title(), f"{name} team", "A purpose.", reads_from)


def state(**changes: object) -> PlatformState:
    values = {"now": DAY_ONE + timedelta(hours=8), "units": (CRM,), "projects": (project("gold_sales", "silver"),),
              "verdicts": (verdict("crm", 1, "processed"),)} | changes
    return PlatformState(**values)


def model(name: str, key: tuple[str, ...], **columns: str) -> PublishedModel:
    return PublishedModel(name, f"About {name}.", "One row per key.", key,
                          tuple(PublishedColumn(c, t, f"The {c}.") for c, t in columns.items()))


SILVER = Interface("silver", "1.0", (
    model("order_line", ("order_id", "line_no"), order_id="varchar", line_no="number(10,0)", sku="varchar",
          ordered_at="timestamp_ntz", is_deleted="boolean"),
    model("product", ("sku",), sku="varchar", unit_price="number(12,2)", is_deleted="boolean"),
    model("product_history", ("sku",), product_version_id="varchar", sku="varchar", category="varchar",
          version_no="number(38,0)", valid_from="timestamp_ntz", valid_to="timestamp_ntz", is_current="boolean",
          is_deleted="boolean"),
))
