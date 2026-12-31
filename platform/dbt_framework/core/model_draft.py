"""Write a Gold model from choices on a form: which rows, which related tables, which columns, which sums.

Keys and history are where new analysts go wrong, and the published interface already knows both.
Pure: choices in, SQL and descriptions out.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass

from .interface import Interface, PublishedColumn, PublishedModel

# Columns that manage history and loading rather than describe the business.
HOUSEKEEPING = ("is_deleted", "changed_at", "version_no", "valid_from", "valid_to", "is_current",
                "batch_seq", "step_id", "loaded_at")
OWN_FORMULA = "formula"
# What the form offers, as SQL and in words.
CALCULATIONS = {
    "sum": ("sum({})", "Total"),
    "avg": ("avg({})", "Average"),
    "min": ("min({})", "Lowest"),
    "max": ("max({})", "Highest"),
    "count": ("count({})", "Number of rows with a value in"),
    "count_distinct": ("count(distinct {})", "Number of different values of"),
    OWN_FORMULA: ("{}", "Your own formula"),
}
NAME = re.compile(r"[a-z][a-z0-9_]{0,60}")
SOURCE = re.compile(r"\{\{ source\('(\w+)', '(\w+)'\) \}\}")
AS_AT = re.compile(r"\{\{ as_at\('(\w+)', '([\w.]+)'\) \}\}")


@dataclass(frozen=True)
class Calculation:
    name: str
    kind: str      # a key of CALCULATIONS
    of: str        # table.column, or SQL when the kind is a formula

    @property
    def sql(self) -> str:
        return CALCULATIONS[self.kind][0].format(self.of.strip())

    @property
    def description(self) -> str:
        words = CALCULATIONS[self.kind][1]
        return f"Calculated as {self.of.strip()}." if self.kind == OWN_FORMULA else f"{words} {self.of}."


@dataclass(frozen=True)
class Draft:
    main: str                                  # project.model whose rows are kept
    related: tuple[str, ...] = ()              # project.model, each joined on its key
    moment: str = ""                           # column of the main table: show history as it was then
    columns: tuple[str, ...] = ()              # table.column
    calculations: tuple[Calculation, ...] = ()
    is_summary: bool = False                   # one row for each combination of the columns


def related_models(interfaces: tuple[Interface, ...], main: str) -> tuple[str, ...]:
    """Models that can be joined to the main one without multiplying its rows."""
    main_columns = {c.name for c in find_model(interfaces, main).columns}
    return tuple(
        f"{interface.project}.{model.name}"
        for interface in interfaces for model in interface.models
        if f"{interface.project}.{model.name}" != main and model.key and set(model.key) <= main_columns
        and model.name != _alias(main)
    )


def moments_in(interfaces: tuple[Interface, ...], main: str) -> tuple[str, ...]:
    """Columns of the main model that can say 'as it was at this moment'."""
    return tuple(c.name for c in find_model(interfaces, main).columns
                 if c.data_type.startswith(("timestamp", "date")) and c.name not in ("valid_to", "loaded_at"))


def columns_offered(interfaces: tuple[Interface, ...], main: str,
                    related: tuple[str, ...]) -> dict[str, PublishedColumn]:
    """Every column to choose from, by table.column. A name that occurs twice comes from the first table."""
    offered = {f"{_alias(main)}.{c.name}": c for c in find_model(interfaces, main).columns}
    taken = {c.name for c in offered.values()}
    for name in related:
        new = [c for c in find_model(interfaces, name).columns
               if c.name not in taken and c.name not in HOUSEKEEPING and not c.name.endswith("_version_id")]
        taken |= {c.name for c in new}
        offered |= {f"{_alias(name)}.{c.name}": c for c in new}
    return offered


def columns_at_first(offered: dict[str, PublishedColumn]) -> tuple[str, ...]:
    """What is chosen before anyone changes it: everything that describes the business."""
    return tuple(name for name, column in offered.items() if column.name not in HOUSEKEEPING)


def calculations_offered(is_summary: bool) -> tuple[str, ...]:
    """Totals and counts need rows to be added together. A formula works either way."""
    return tuple(CALCULATIONS) if is_summary else (OWN_FORMULA,)


def columns_for(kind: str, offered: dict[str, PublishedColumn]) -> tuple[str, ...]:
    """Columns that a calculation makes sense for."""
    only_numbers = kind in ("sum", "avg")
    return tuple(name for name, column in offered.items()
                 if not only_numbers or column.data_type.startswith(("number", "float")))


def keep_choice(chosen: tuple[str, ...], offered_before: tuple[str, ...],
                offered: dict[str, PublishedColumn]) -> tuple[str, ...]:
    """The choice after a table was added or removed. A new table brings its columns, the rest stays as it was."""
    new = [name for name in columns_at_first(offered) if name not in offered_before]
    return tuple(name for name in offered if name in chosen or name in new)


def problems_with_draft(interfaces: tuple[Interface, ...], draft: Draft) -> tuple[str, ...]:
    """Reasons this draft cannot be built. Empty means it is ready."""
    names = _output_names(draft)
    repeated = sorted({name for name in names if names.count(name) > 1})
    missing = [f"{_alias(draft.main)}.{k}" for k in _row_key(find_model(interfaces, draft.main))
               if f"{_alias(draft.main)}.{k}" not in draft.columns]
    checks = (
        (not draft.columns, "Choose at least one column."),
        (not draft.is_summary and bool(draft.columns) and bool(missing),
         f"Keep {' and '.join(missing)}, because that is what tells the rows apart."),
        (bool(repeated), f"Two columns are called {', '.join(repeated)}. Rename one."),
        *(problem for calculation in draft.calculations for problem in _calculation_checks(calculation)),
    )
    return tuple(message for failed, message in checks if failed)


def _calculation_checks(calculation: Calculation) -> tuple[tuple[bool, str], ...]:
    label = calculation.name or "the new calculation"
    return (
        (not NAME.fullmatch(calculation.name),
         f"Name {label} with lower-case letters, digits and underscores."),
        (not calculation.of.strip(), f"Say what {label} is calculated from."),
        # The formula becomes part of a dbt model, where these would do more than calculate.
        (any(mark in calculation.of for mark in ("{{", "{%", "{#", ";", "--", "/*")),
         f"Leave dbt code, comments and semicolons out of {label}."),
    )


def draft_query(interfaces: tuple[Interface, ...], draft: Draft) -> str:
    """The model as dbt SQL."""
    main_model = find_model(interfaces, draft.main)
    main_alias = _alias(draft.main)
    columns = [*draft.columns, *(f"{c.sql} as {c.name}" for c in draft.calculations)]
    joins = "".join(_join(find_model(interfaces, name), name, main_alias, draft.moment) for name in draft.related)
    only_active = f"\nwhere not {main_alias}.is_deleted" if _has(main_model, "is_deleted") else ""
    grouped = "\ngroup by\n    " + ",\n    ".join(draft.columns) if draft.is_summary else ""
    return ("select\n    " + ",\n    ".join(columns)
            + f"\nfrom {_source(draft.main)} as {main_alias}{joins}{only_active}{grouped}\n")


def describe_draft(interfaces: tuple[Interface, ...], draft: Draft, name: str, description: str,
                   types: dict[str, str]) -> PublishedModel:
    """The published model a draft becomes. types holds the data type of each calculation, from Snowflake."""
    offered = columns_offered(interfaces, draft.main, draft.related)
    key = tuple(_column_name(c) for c in draft.columns) if draft.is_summary \
        else _row_key(find_model(interfaces, draft.main))
    calculated = tuple(PublishedColumn(c.name, types.get(c.name, ""), c.description) for c in draft.calculations)
    return PublishedModel(name, description, f"One row per {', '.join(key)}.", key,
                          tuple(offered[c] for c in draft.columns) + calculated)


def runnable(sql: str, database: Callable[[str], str]) -> str:
    """The same query with the dbt parts filled in, so it can run outside dbt."""
    with_tables = SOURCE.sub(lambda m: f"{database(m[1])}.published.{m[2]}", sql)
    return AS_AT.sub(lambda m: f"({m[1]}.valid_from <= {m[2]} or {m[1]}.version_no = 1) "
                               f"and ({m[1]}.valid_to > {m[2]} or {m[1]}.valid_to is null)", with_tables)


def tables_read(sql: str) -> tuple[tuple[str, str], ...]:
    """(project, model) for every table a model reads from another project."""
    return tuple(dict.fromkeys(SOURCE.findall(sql)))


def find_model(interfaces: tuple[Interface, ...], name: str) -> PublishedModel:
    project, model = name.split(".")
    return next(m for i in interfaces if i.project == project for m in i.models if m.name == model)


def _row_key(model: PublishedModel) -> tuple[str, ...]:
    """What tells the rows apart. In a history table, that is the version."""
    version = tuple(c.name for c in model.columns if c.name.endswith("_version_id"))
    return version[:1] if _has(model, "version_no") and version else model.key


def _join(model: PublishedModel, name: str, main_alias: str, moment: str) -> str:
    alias = _alias(name)
    on_key = "\n    and ".join(f"{alias}.{k} = {main_alias}.{k}" for k in model.key)
    if not _has(model, "version_no"):
        version = ""
    elif moment:
        version = f"\n    and {{{{ as_at('{alias}', '{main_alias}.{moment}') }}}}"
    else:
        version = f"\n    and {alias}.is_current"
    return f"\nleft join {_source(name)} as {alias}\n    on {on_key}{version}"


def _source(name: str) -> str:
    project, model = name.split(".")
    return f"{{{{ source('{project}', '{model}') }}}}"


def _alias(name: str) -> str:
    return name.split(".")[1]


def _column_name(qualified: str) -> str:
    return qualified.split(".")[1]


def _output_names(draft: Draft) -> list[str]:
    return [*map(_column_name, draft.columns), *(c.name for c in draft.calculations if c.name)]


def _has(model: PublishedModel, column: str) -> bool:
    return any(c.name == column for c in model.columns)
