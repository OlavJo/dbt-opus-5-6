"""What the simulated source systems deliver. Pure and repeatable: load n is always the same.

Loads 1 to 9 are written by hand in loads/ and tell a story. Later loads are generated.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import lru_cache

import yaml

from ..resources import read_all

FIRST_EXTRACT = datetime(2026, 3, 2, 22, 0)
SAME_AS_PREVIOUS = "same as previous load"
# Column names in the load files, and the audit columns they fill in Bronze.
AUDIT_COLUMNS = {"op": "_op", "seq": "_source_seq", "changed_at": "_changed_at"}

Row = dict[str, str | None]


@dataclass(frozen=True)
class Delivery:
    """One batch from one unit. declared_rows is what the source claims to have sent."""
    unit: str
    batch_seq: int
    extracted_at: datetime
    tables: dict[str, tuple[Row, ...]]
    declared_rows: dict[str, int]


@dataclass(frozen=True)
class ScriptedAction:
    action: str
    item_key: str
    reason: str


@dataclass(frozen=True)
class Load:
    number: int
    title: str
    story: str
    look_at: tuple[str, ...]
    deliveries: tuple[Delivery, ...]
    operator: tuple[ScriptedAction, ...] = ()
    expect: dict = field(default_factory=dict)


def clock(load_number: int) -> datetime:
    """The simulated time at which a load is extracted: one load a day, at 22:00."""
    return FIRST_EXTRACT + timedelta(days=load_number - 1)


def pipeline_time(load_number: int) -> datetime:
    """The simulated time at which the pipeline looks at a load: 06:00 the next morning."""
    return clock(load_number) + timedelta(hours=8)


def parse_table(text: str) -> tuple[Row, ...]:
    """Read a pipe-separated table. An empty cell is a missing value."""
    lines = [[cell.strip() for cell in line.split("|")] for line in text.strip().splitlines()]
    header = [AUDIT_COLUMNS.get(name, name) for name in lines[0]]
    return tuple({name: cell or None for name, cell in zip(header, line, strict=True)} for line in lines[1:])


@lru_cache(maxsize=1)
def scripted_loads() -> tuple[Load, ...]:
    """Every hand-written load, in order."""
    loads: tuple[Load, ...] = ()
    latest: dict[tuple[str, str], tuple[Row, ...]] = {}
    for text in read_all("simulation/loads", ".yml").values():
        load = _parse_load(yaml.safe_load(text), latest)
        latest = latest | {(d.unit, table): rows for d in load.deliveries for table, rows in d.tables.items()}
        loads += (load,)
    return loads


def _parse_load(content: dict, latest: dict[tuple[str, str], tuple[Row, ...]]) -> Load:
    return Load(
        number=content["load"],
        title=content["title"],
        story=" ".join(content["story"].split()),
        look_at=tuple(content["look_at"]),
        deliveries=tuple(_parse_delivery(name, d, latest) for name, d in content["deliveries"].items()),
        operator=tuple(ScriptedAction(a["action"], a["item"], a["reason"]) for a in content.get("operator", [])),
        expect=content.get("expect", {}),
    )


def _parse_delivery(name: str, content: dict, latest: dict[tuple[str, str], tuple[Row, ...]]) -> Delivery:
    unit = content.get("unit", name)
    tables = {
        table: latest[unit, table] if text == SAME_AS_PREVIOUS else parse_table(text)
        for table, text in content["tables"].items()
    }
    actual = {table: len(rows) for table, rows in tables.items()}
    return Delivery(unit, content["batch"], clock(content["batch"]), tables, actual | content.get("declared_rows", {}))
