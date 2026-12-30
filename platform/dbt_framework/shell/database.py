"""The few ways the framework talks to Snowflake. Everything else in shell/ goes through here."""

from dataclasses import dataclass
from typing import Any

from snowflake.snowpark import Session


@dataclass(frozen=True)
class Environment:
    """One complete copy of the platform. All its databases start with the same name."""
    name: str

    @property
    def control(self) -> str:
        return f"{self.name}_CONTROL"

    @property
    def registry(self) -> str:
        return f"{self.control}.REGISTRY"

    @property
    def ops(self) -> str:
        return f"{self.control}.OPS"

    @property
    def app(self) -> str:
        return f"{self.control}.APP"

    @property
    def target(self) -> str:
        """The dbt profile target for this environment."""
        return self.name.lower()

    def database(self, name: str) -> str:
        return f"{self.name}_{name.upper()}"


def query(session: Session, sql: str, *params: Any) -> list[dict[str, Any]]:
    """Rows as dictionaries with lower-case names."""
    rows = session.sql(sql, params=list(params)).collect() if params else session.sql(sql).collect()
    return [{name.lower(): value for name, value in row.as_dict().items()} for row in rows]


def execute(session: Session, sql: str, *params: Any) -> None:
    query(session, sql, *params)


def insert(session: Session, table: str, rows: list[dict[str, Any]]) -> None:
    """Insert rows that all have the same columns."""
    if not rows:
        return
    columns = list(rows[0])
    values = [row[column] for row in rows for column in columns]
    # Inside a procedure, Snowpark binds None as the text 'None', so a missing value is written as null.
    marks = iter("null" if value is None else "?" for value in values)
    tuples = ", ".join("(" + ", ".join(next(marks) for _ in columns) + ")" for _ in rows)
    execute(session, f"insert into {table} ({', '.join(columns)}) values {tuples}",
            *(_bindable(value) for value in values if value is not None))


def replace_rows(session: Session, table: str, project: str, rows: list[dict[str, Any]]) -> None:
    """Swap all rows of one project in a registry table."""
    execute(session, f"delete from {table} where project = ?", project)
    insert(session, table, rows)


def run_script(session: Session, script: str, **values: str) -> None:
    """Run a SQL file whose statements end with a semicolon at the end of a line."""
    for name, value in values.items():
        script = script.replace("{{" + name + "}}", value)
    without_comments = "\n".join(line for line in script.splitlines() if not line.strip().startswith("--"))
    for statement in without_comments.split(";\n"):
        if statement.strip(" ;\n"):
            execute(session, statement.strip(" ;\n"))


def tables_in(session: Session, database: str) -> dict[tuple[str, str], tuple[str, ...]]:
    """Every table and view as (SCHEMA, TABLE), with its column names in lower case."""
    rows = query(session, f"select table_schema, table_name, column_name from {database}.information_schema.columns "
                          "where table_schema <> 'INFORMATION_SCHEMA' order by ordinal_position")
    tables: dict[tuple[str, str], tuple[str, ...]] = {}
    for row in rows:
        name = (row["table_schema"], row["table_name"])
        tables[name] = (*tables.get(name, ()), row["column_name"].lower())
    return tables


def columns_of(session: Session, database: str, schema: str, table: str) -> tuple[str, ...]:
    """Column names in lower case, in table order. Empty when the table does not exist."""
    rows = query(
        session,
        f"select column_name from {database}.information_schema.columns "
        "where table_schema = ? and table_name = ? order by ordinal_position",
        schema.upper(), table.upper(),
    )
    return tuple(row["column_name"].lower() for row in rows)


def _bindable(value: Any) -> Any:
    return value.strftime("%Y-%m-%d %H:%M:%S") if hasattr(value, "strftime") else value
