"""What needs a person, in words that person can act on.

The list is worked out from the current state each time. Nothing is stored, so an item disappears
by itself once its cause is gone, and it cannot go stale.
"""

from datetime import timedelta

from .gate import batch_key, rows
from .model import AttentionItem, BatchVerdict, NodeResult, PlatformState, ProjectStatus, RejectedGroup, SourceUnit

SEVERITY_ORDER = ("act", "check", "note")
# How long past its due time a delivery may be before anyone is told.
LATE_GRACE = timedelta(hours=6)


def needs_attention(state: PlatformState) -> tuple[AttentionItem, ...]:
    """Every open item, most urgent first."""
    acknowledged = {(a.item_key, a.evidence) for a in state.actions if a.action == "acknowledge"}
    items = (
        *_unfinished_run(state),
        *(item for verdict in state.verdicts for item in _held_batch(verdict, state)),
        *(item for status in state.statuses for item in _project(status, state)),
        *(item for unit in state.units for item in _late_unit(unit, state)),
        *(_rejected_rows(group, state) for group in state.rejected),
        *(item for unit in state.units for item in _new_columns(unit, state)),
    )
    return tuple(sorted(
        (item for item in items if (item.key, item.evidence) not in acknowledged),
        key=lambda item: (SEVERITY_ORDER.index(item.severity), item.key),
    ))


def _unfinished_run(state: PlatformState) -> tuple[AttentionItem, ...]:
    if not state.unfinished_run:
        return ()
    return (AttentionItem(
        key=f"run_unfinished/{state.unfinished_run}",
        severity="act",
        title=f"{state.unfinished_run} stopped without finishing",
        what_happened="The run started but never reported an end. It was probably cancelled or timed out.",
        effect="Published tables are unchanged since the last completed step.",
        what_to_do="Start the pipeline again. It continues with the batches that were not processed.",
        runbook="pipeline-stopped",
        owner="Platform team",
        actions=("run_pipeline",),
    ),)


def _held_batch(verdict: BatchVerdict, state: PlatformState) -> tuple[AttentionItem, ...]:
    if verdict.state != "held":
        return ()
    unit = _unit(state, verdict.unit)
    waiting = sum(1 for v in state.verdicts if v.unit == verdict.unit and v.state == "waiting")
    blocking = tuple(f for f in verdict.findings if f.is_blocking)
    also_waiting = f" {waiting} later batch{'es wait' if waiting > 1 else ' waits'} behind it." if waiting else ""
    return (AttentionItem(
        key=batch_key(verdict.unit, verdict.batch_seq),
        severity="act",
        title=f"Batch {verdict.batch_seq} from {verdict.unit} is held",
        what_happened=" ".join(f.message for f in blocking),
        effect=f"Silver keeps showing the previous {verdict.unit} batch.{also_waiting} Other units carry on.",
        what_to_do=f"Ask the {unit.owner} to resend batch {verdict.batch_seq}. A complete resend is picked up "
                   "by itself. If the batch is right as it is, accept it. If it will never be right, skip it.",
        runbook="batch-held",
        owner=unit.owner,
        actions=("accept_batch", "skip_batch"),
        details=tuple(f.message for f in verdict.findings),
    ),)


def _project(status: ProjectStatus, state: PlatformState) -> tuple[AttentionItem, ...]:
    owner = next((p.owner for p in state.projects if p.project == status.project), "Platform team")
    if status.status == "blocked":
        return (AttentionItem(
            key=f"project_blocked/{status.project}",
            severity="check",
            title=f"{status.project} is waiting for another project",
            what_happened=status.message,
            effect=f"{status.project} still shows the results of its last good run.",
            what_to_do="Fix the project it waits for. This one then runs by itself.",
            runbook="project-failed",
            owner=owner,
        ),)
    broken = tuple(r for r in status.results if r.status in ("error", "fail"))
    warned = tuple(r for r in status.results if r.status == "warn")
    if status.status == "failed":
        return (_failed_project(status, broken, owner),)
    return tuple(_warning(status, result, owner) for result in warned)


def _failed_project(status: ProjectStatus, broken: tuple[NodeResult, ...], owner: str) -> AttentionItem:
    first = broken[0] if broken else None
    if first and first.resource_type == "test":
        happened = f"The check {first.node_name} found {rows(first.failures)}. {first.explanation}".strip()
        advice = "Look at the failing rows, then correct the data at its source or change the model."
    elif first:
        happened = f"The model {first.node_name} could not be built. Snowflake said: {first.message}"
        advice = "Correct the model, deploy the project and run it again."
    else:
        happened = f"dbt could not start the project. It said: {status.message}"
        advice = "Open the run for the full message, correct the project, deploy it and run it again."
    return AttentionItem(
        key=f"project_failed/{status.project}",
        severity="act",
        title=f"{status.project} failed",
        what_happened=happened,
        effect="Tables after the failure were not rebuilt. They still show the last good results.",
        what_to_do=advice,
        runbook="project-failed",
        owner=owner,
        actions=("run_project",),
        details=tuple(f"{r.node_name}: {r.message or r.status}" for r in broken),
        failing_rows_sql=first.failing_rows_sql if first else "",
    )


def _warning(status: ProjectStatus, result: NodeResult, owner: str) -> AttentionItem:
    return AttentionItem(
        key=f"check_warned/{status.project}/{result.node_name}",
        severity="check",
        title=f"A check in {status.project} gave a warning",
        what_happened=f"The check {result.node_name} found {rows(result.failures)}. {result.explanation}".strip(),
        effect="The project finished. The rows in question are in the published tables.",
        what_to_do="Look at the failing rows and decide whether they matter.",
        runbook="project-failed",
        owner=owner,
        actions=("acknowledge",),
        failing_rows_sql=result.failing_rows_sql,
        evidence=rows(result.failures),
    )


def _late_unit(unit: SourceUnit, state: PlatformState) -> tuple[AttentionItem, ...]:
    arrivals = tuple(v.extracted_at for v in state.verdicts if v.unit == unit.unit)
    allowed = timedelta(hours=unit.expected_every_hours) + LATE_GRACE
    if not arrivals or state.now - max(arrivals) <= allowed:
        return ()
    return (AttentionItem(
        key=f"unit_late/{unit.unit}",
        severity="check",
        title=f"{unit.unit} is late",
        what_happened=f"The last batch is from {max(arrivals):%d %B %H:%M}. "
                      f"One is expected every {unit.expected_every_hours} hours.",
        effect=f"Everything built from {unit.unit} is out of date. It is not wrong.",
        what_to_do=f"Ask the {unit.owner} whether the delivery failed. Late batches are picked up by themselves.",
        runbook="unit-late",
        owner=unit.owner,
    ),)


def _rejected_rows(group: RejectedGroup, state: PlatformState) -> AttentionItem:
    owner = _unit(state, group.unit).owner
    return AttentionItem(
        key=f"rejected_rows/{group.unit}/{group.table}",
        severity="check",
        title=f"{rows(group.row_count)} of {group.unit}.{group.table} left out",
        what_happened=f"Silver could not accept {rows(group.row_count)}. For example: {group.example}.",
        effect="The other rows went through. Where an earlier good version exists, Silver keeps showing it.",
        what_to_do=f"Ask the {owner} to correct the record. Once a good version arrives, this item closes. "
                   "If no correction will come, acknowledge it.",
        runbook="rows-rejected",
        owner=owner,
        actions=("acknowledge",),
        evidence=f"{group.row_count} rows, latest in batch {group.latest_batch_seq}",
    )


def _new_columns(unit: SourceUnit, state: PlatformState) -> tuple[AttentionItem, ...]:
    """Reported once per column, however many batches carry it."""
    columns = sorted({(f.table, f.column) for v in state.verdicts if v.unit == unit.unit
                      for f in v.findings if f.code == "new_column"})
    return tuple(AttentionItem(
        key=f"new_column/{unit.unit}/{table}/{column}",
        severity="note",
        title=f"New column {column} in {unit.unit}.{table}",
        what_happened=f"{table} now has a column, {column}, that Silver does not read.",
        effect="None. Silver reads only the columns it knows.",
        what_to_do="If it is useful, add it to the Silver staging model and to the source file. "
                   "Otherwise acknowledge it.",
        runbook="new-column",
        owner="Data engineering",
        actions=("acknowledge",),
    ) for table, column in columns)


def _unit(state: PlatformState, name: str) -> SourceUnit:
    return next(unit for unit in state.units if unit.unit == name)

