"""Play the source systems: write simulated deliveries to the landing databases, as a loading team would."""

from datetime import datetime

from snowflake.snowpark import Session

from ..simulation.generated import load as load_number
from ..simulation.scenario import Delivery, Load, Row, pipeline_time
from ..simulation.units import LANDING_PLACES, place
from .database import Environment, columns_of, execute, insert, query
from .decisions import open_items, record_action
from .state import read_setting

AUDIT_TYPES = {
    "_batch_seq": "number(38,0)", "_row_no": "number(38,0)", "_extracted_at": "timestamp_ntz",
    "_loaded_at": "timestamp_ntz", "_op": "varchar", "_source_seq": "number(38,0)", "_changed_at": "timestamp_ntz",
}
HISTORY_TABLES = ("pipeline_run", "step_run", "processed_batch", "node_result", "operator_action")


def last_load(session: Session, env: Environment) -> int:
    return int(read_setting(session, env, "last_load") or 0)


def deliver_next_load(session: Session, env: Environment) -> Load:
    """Land the next load and move the simulated clock to the next morning."""
    load = load_number(last_load(session, env) + 1)
    for action in load.operator:
        open_now = {item.key: item for item in open_items(session, env)}
        if action.item_key not in open_now:
            raise ValueError(f"Load {load.number} expects {action.item_key} to be open, but it is not.")
        record_action(session, env, open_now[action.item_key], action.action, "Simulated operator", action.reason)
    for delivery in load.deliveries:
        _land(session, env, delivery)
    _write_setting(session, env, "last_load", str(load.number))
    _write_setting(session, env, "simulated_now", pipeline_time(load.number).isoformat())
    return load


def reset(session: Session, env: Environment, keep_request: str = "") -> None:
    """Empty the environment, back to before load 1. Registered projects stay registered."""
    projects = query(session, f"select project from {env.registry}.project")
    databases = [place_.database for place_ in LANDING_PLACES] + [p["project"] for p in projects]
    for database in databases:
        name = env.database(database)
        # Schemas stay, because the permissions of the reading projects hang on them.
        for item in query(session, f"select table_schema, table_name, table_type from {name}.information_schema.tables "
                                   "where table_schema <> 'INFORMATION_SCHEMA'"):
            kind = "view" if item["table_type"] == "VIEW" else "table"
            execute(session, f"drop {kind} if exists {name}.{item['table_schema']}.{item['table_name']}")
    for table in HISTORY_TABLES:
        execute(session, f"delete from {env.ops}.{table}")
    # Requests still waiting, and the one that asked for this reset, are kept.
    execute(session, f"delete from {env.ops}.run_request where status <> 'waiting' and request_id <> ?", keep_request)
    execute(session, f"delete from {env.registry}.setting where name in ('last_load', 'simulated_now')")


def _land(session: Session, env: Environment, delivery: Delivery) -> None:
    """Load one batch: mark it LOADING, write the rows, mark it COMPLETE. A resend replaces the batch."""
    target = place(delivery.unit)
    database = env.database(target.database)
    _create_control_table(session, database)
    execute(session, f"delete from {database}.load_control.batch where batch_seq = ?", delivery.batch_seq)
    insert(session, f"{database}.load_control.batch", [
        {"batch_seq": delivery.batch_seq, "table_name": table, "extracted_at": delivery.extracted_at,
         "load_status": "LOADING", "declared_rows": declared, "loaded_at": datetime.now()}
        for table, declared in delivery.declared_rows.items()
    ])
    for table, rows in delivery.tables.items():
        _land_table(session, database, target.schema, table, rows, delivery)
    execute(session, f"update {database}.load_control.batch set load_status = 'COMPLETE' where batch_seq = ?",
            delivery.batch_seq)


def _land_table(session: Session, database: str, schema: str, table: str, rows: tuple[Row, ...],
                delivery: Delivery) -> None:
    name = f"{database}.{schema}.{table}"
    existing = columns_of(session, database, schema, table)
    if not existing:
        execute(session, f"create schema if not exists {database}.{schema}")
        execute(session, f"create table {name} ({', '.join(_definition(c) for c in _landing_columns(rows))})")
    for column in _landing_columns(rows):
        if existing and column not in existing:
            execute(session, f"alter table {name} add column {_definition(column)}")
    execute(session, f"delete from {name} where _batch_seq = ?", delivery.batch_seq)
    insert(session, name, [
        row | {"_batch_seq": delivery.batch_seq, "_row_no": row_no, "_extracted_at": delivery.extracted_at,
               "_loaded_at": datetime.now()}
        for row_no, row in enumerate(rows, start=1)
    ])


def _landing_columns(rows: tuple[Row, ...]) -> tuple[str, ...]:
    """Business columns as text, exactly as sent, then the audit columns the loader adds."""
    business = [c for c in rows[0] if c not in AUDIT_TYPES]
    audit = [c for c in rows[0] if c in AUDIT_TYPES] + ["_batch_seq", "_row_no", "_extracted_at", "_loaded_at"]
    return (*business, *audit)


def _definition(column: str) -> str:
    return f"{column} {AUDIT_TYPES.get(column, 'varchar')}"


def _create_control_table(session: Session, database: str) -> None:
    execute(session, f"create schema if not exists {database}.load_control")
    execute(session, f"create table if not exists {database}.load_control.batch (batch_seq number(38,0), "
                     "table_name varchar, extracted_at timestamp_ntz, load_status varchar, "
                     "declared_rows number(38,0), loaded_at timestamp_ntz)")


def _write_setting(session: Session, env: Environment, name: str, value: str) -> None:
    execute(session, f"delete from {env.registry}.setting where name = ?", name)
    insert(session, f"{env.registry}.setting", [{"name": name, "setting_value": value}])
