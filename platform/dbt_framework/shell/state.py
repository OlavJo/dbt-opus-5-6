"""Read the platform's state from Snowflake into the immutable values that core/ works with."""

from datetime import datetime

from snowflake.snowpark import Session

from ..core.gate import judge_unit
from ..core.model import (
    APPEND_ONLY,
    CHANGE_RECORDS,
    Batch,
    BatchVerdict,
    NodeResult,
    OperatorAction,
    PlatformState,
    Project,
    ProjectStatus,
    RejectedGroup,
    SourceTable,
    SourceUnit,
    TableDelivery,
)
from .database import Environment, query, tables_in


def read_state(session: Session, env: Environment) -> PlatformState:
    units = read_units(session, env)
    actions = read_actions(session, env)
    return PlatformState(
        now=read_now(session, env),
        units=units,
        projects=read_projects(session, env),
        verdicts=read_verdicts(session, env, units, actions),
        statuses=read_project_statuses(session, env),
        rejected=_read_rejected(session, env),
        actions=actions,
        unfinished_run=_read_unfinished_run(session, env),
    )


def read_now(session: Session, env: Environment) -> datetime:
    """The simulated clock when the environment has one, otherwise the real time."""
    simulated = read_setting(session, env, "simulated_now")
    if simulated:
        return datetime.fromisoformat(simulated)
    return query(session, "select current_timestamp()::timestamp_ntz as now")[0]["now"]


def read_setting(session: Session, env: Environment, name: str) -> str:
    rows = query(session, f"select setting_value from {env.registry}.setting where name = ?", name)
    return rows[0]["setting_value"] if rows else ""


def read_projects(session: Session, env: Environment) -> tuple[Project, ...]:
    rows = query(session, f"""
        select project.*, coalesce(project.deployed_at > step.started_at, false) as is_changed
        from {env.registry}.project as project
        left join (select project, max(started_at) as started_at from {env.ops}.step_run group by project) as step
            on step.project = project.project
        order by project.layer desc, project.project
    """)
    return tuple(Project(r["project"], r["layer"], r["title"], r["owner"], r["purpose"],
                         _split(r["reads_from"]), r["is_enabled"], r["is_changed"]) for r in rows)


def read_units(session: Session, env: Environment) -> tuple[SourceUnit, ...]:
    tables = tuple(
        SourceTable(r["unit"], r["table_name"], r["load_pattern"], _split(r["key_columns"]), _split(r["columns"]))
        for r in query(session, f"select * from {env.registry}.source_table order by unit, table_name")
    )
    return tuple(
        SourceUnit(r["unit"], r["title"], r["owner"], r["database_name"], r["schema_name"],
                   int(r["expected_every_hours"]), tuple(t for t in tables if t.unit == r["unit"]))
        for r in query(session, f"select * from {env.registry}.source_unit order by unit")
    )


def read_actions(session: Session, env: Environment) -> tuple[OperatorAction, ...]:
    rows = query(session, f"select * from {env.ops}.operator_action order by acted_at")
    return tuple(OperatorAction(r["item_key"], r["action"], r["actor"], r["reason"], r["evidence"] or "")
                 for r in rows)


def read_verdicts(session: Session, env: Environment, units: tuple[SourceUnit, ...],
                  actions: tuple[OperatorAction, ...]) -> tuple[BatchVerdict, ...]:
    processed = query(session, f"select unit, batch_seq from {env.ops}.processed_batch")
    return tuple(
        verdict for unit in units
        for verdict in judge_unit(
            unit, read_batches(session, unit),
            frozenset(int(r["batch_seq"]) for r in processed if r["unit"] == unit.unit), actions)
    )


def read_batches(session: Session, unit: SourceUnit) -> tuple[Batch, ...]:
    """Compare what the loader's control table says with what is really in the landing tables."""
    landed = tables_in(session, unit.database)
    if ("LOAD_CONTROL", "BATCH") not in landed:
        return ()
    control = query(session, f"select * from {unit.database}.load_control.batch order by batch_seq, table_name")
    tables = {t.table: t for t in unit.tables if (unit.schema.upper(), t.table.upper()) in landed}
    counts = {name: _count_rows(session, unit, table) for name, table in tables.items()}
    landed_columns = {name: _business_columns(landed[unit.schema.upper(), name.upper()]) for name in tables}
    newest = {name: max((r["batch_seq"] for r in control if r["table_name"] == name), default=0) for name in tables}

    def delivery(row: dict) -> TableDelivery:
        name = row["table_name"]
        landed, repeated = counts.get(name, {}).get(int(row["batch_seq"]), (0, 0))
        # Only the newest batch says anything about the columns the table has now.
        is_newest = row["batch_seq"] == newest.get(name)
        columns = landed_columns[name] if name in tables and is_newest else getattr(tables.get(name), "columns", ())
        return TableDelivery(name, row["load_status"], int(row["declared_rows"]), landed, repeated, columns)

    return tuple(
        Batch(unit.unit, int(seq), max(r["extracted_at"] for r in rows), tuple(delivery(r) for r in rows))
        for seq in sorted({r["batch_seq"] for r in control})
        if (rows := [r for r in control if r["batch_seq"] == seq])
    )


def read_project_statuses(session: Session, env: Environment) -> tuple[ProjectStatus, ...]:
    """The latest finished step of every project, with its dbt results."""
    steps = query(session, f"""
        select step.*
        from {env.ops}.step_run as step
        where step.status <> 'running'
        qualify row_number() over (partition by step.project order by step.started_at desc, step.step_id desc) = 1
        order by step.project
    """)
    return tuple(
        ProjectStatus(s["project"], s["status"], s["run_id"], s["message"] or "",
                      read_step_results(session, env, s["step_id"]))
        for s in steps
    )


def read_step_results(session: Session, env: Environment, step_id: str) -> tuple[NodeResult, ...]:
    rows = query(session, f"select * from {env.ops}.node_result where step_id = ? order by recorded_at, node_name",
                 step_id)
    return tuple(NodeResult(r["project"], r["node_name"], r["resource_type"], r["attached_to"] or "", r["status"],
                            int(r["failures"] or 0), r["message"] or "", r["explanation"] or "",
                            r["failing_rows_sql"] or "") for r in rows)


def _count_rows(session: Session, unit: SourceUnit, table: SourceTable) -> dict[int, tuple[int, int]]:
    """Rows landed per batch, and how many of them an earlier batch had already delivered."""
    identity = {CHANGE_RECORDS: "_source_seq", APPEND_ONLY: ", ".join(table.key)}.get(table.load_pattern)
    first_seen = f"min(_batch_seq) over (partition by {identity})" if identity else "_batch_seq"
    rows = query(session, f"""
        with landed as (
            select _batch_seq, {first_seen} as first_batch_seq
            from {unit.database}.{unit.schema}.{table.table}
        )
        select _batch_seq as batch_seq, count(*) as landed_rows,
            count_if(first_batch_seq < _batch_seq) as repeated_rows
        from landed
        group by _batch_seq
    """)
    return {int(r["batch_seq"]): (int(r["landed_rows"]), int(r["repeated_rows"])) for r in rows}


def _business_columns(columns: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(c for c in columns if not c.startswith("_"))


def _read_rejected(session: Session, env: Environment) -> tuple[RejectedGroup, ...]:
    if ("QUALITY", "REJECTED_ROWS") not in tables_in(session, env.database("silver")):
        return ()
    rows = query(session, f"""
        select unit, table_name, count(*) as row_count, max(batch_seq) as latest_batch_seq,
            min(row_key || ': ' || rejection_reason) as example
        from {env.database('silver')}.quality.rejected_rows
        where not is_corrected
        group by unit, table_name
        order by unit, table_name
    """)
    return tuple(RejectedGroup(r["unit"], r["table_name"], int(r["row_count"]), int(r["latest_batch_seq"]),
                               r["example"]) for r in rows)


def _read_unfinished_run(session: Session, env: Environment) -> str:
    """A run still marked running although no request is being worked on was cut off."""
    rows = query(session, f"""
        select run_id
        from {env.ops}.pipeline_run
        where status = 'running'
            and not exists (select 1 from {env.ops}.run_request where status = 'running')
        order by run_id desc
        limit 1
    """)
    return rows[0]["run_id"] if rows else ""


def _split(text: str | None) -> tuple[str, ...]:
    return tuple(part for part in (text or "").split(",") if part)
