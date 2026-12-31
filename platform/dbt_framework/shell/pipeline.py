"""Run the pipeline: ask core/ what to do next, do it, write down what happened, repeat."""

from datetime import datetime

from snowflake.snowpark import Session

from ..core.model import Project, SilverCycle
from ..core.planner import SILVER, can_start, failed_upstreams, gold_order, needs_run, next_silver_cycle
from .database import Environment, execute, insert, query
from .dbt_runner import DbtRunner
from .state import read_actions, read_project_statuses, read_projects, read_units, read_verdicts

NOW = "current_timestamp()::timestamp_ntz"


def run_pipeline(session: Session, env: Environment, dbt: DbtRunner, reason: str, requested_by: str,
                 force: str = "") -> str:
    """Bring every project up to date with what has landed. Returns the run's id.

    force names a Gold project to run even when nothing it reads has changed. A project that reads
    something that has never run is left out, forced or not.
    """
    run_id = _start_run(session, env, reason, requested_by)
    cycles, silver_status = _run_silver(session, env, dbt, run_id)
    if silver_status == "success":
        refreshed = frozenset({SILVER} if cycles else ())
        _run_gold(session, env, dbt, run_id, first_step_no=cycles + 1, refreshed=refreshed, force=force)
    _finish_run(session, env, run_id)
    return run_id


def _run_silver(session: Session, env: Environment, dbt: DbtRunner, run_id: str) -> tuple[int, str]:
    """One dbt run per outstanding round of batches. Stops at the first failure."""
    units = read_units(session, env)
    actions = read_actions(session, env)
    is_changed = any(p.is_changed for p in read_projects(session, env) if p.layer == SILVER)
    cycles = 0
    while cycle := next_silver_cycle(read_verdicts(session, env, units, actions), is_changed and cycles == 0):
        cycles += 1
        step_id = _start_step(session, env, run_id, cycles, SILVER, _describe(cycle))
        outcome = dbt(SILVER, _silver_variables(cycle, step_id))
        _finish_step(session, env, step_id, "success" if outcome.succeeded else "failed", outcome.message)
        if not outcome.succeeded:
            return cycles, "failed"
        insert(session, f"{env.ops}.processed_batch", [
            {"unit": unit, "batch_seq": seq, "step_id": step_id, "processed_at": datetime.now()}
            for unit, seq in cycle.batches.items()
        ])
    return cycles, "success"


def _run_gold(session: Session, env: Environment, dbt: DbtRunner, run_id: str, first_step_no: int,
              refreshed: frozenset[str], force: str) -> None:
    """Run the Gold projects that need it, in order. One failure stops only the projects that read it."""
    statuses = {s.project: s.status for s in read_project_statuses(session, env)}
    step_no = first_step_no
    for project in gold_order(read_projects(session, env)):
        due = needs_run(project, statuses, refreshed) or project.project == force
        if not (due and can_start(project, statuses)):
            continue
        status = _run_gold_project(session, env, dbt, run_id, step_no, project, statuses)
        statuses[project.project] = status
        refreshed |= {project.project} if status == "success" else frozenset()
        step_no += 1


def _run_gold_project(session: Session, env: Environment, dbt: DbtRunner, run_id: str, step_no: int,
                      project: Project, statuses: dict[str, str]) -> str:
    step_id = _start_step(session, env, run_id, step_no, project.project, "")
    if failed := failed_upstreams(project, statuses):
        _finish_step(session, env, step_id, "blocked",
                     f"It reads {' and '.join(failed)}, which did not succeed.")
        return "blocked"
    outcome = dbt(project.project, {"step_id": step_id})
    status = "success" if outcome.succeeded else "failed"
    _finish_step(session, env, step_id, status, outcome.message)
    return status


def _silver_variables(cycle: SilverCycle, step_id: str) -> dict:
    return {
        "step_id": step_id,
        "batch_ceiling": cycle.batch_ceiling,
        "skipped_batches": {unit: list(batches) for unit, batches in cycle.skipped_batches.items()},
        "as_of": cycle.as_of,
    }


def _describe(cycle: SilverCycle) -> str:
    return ", ".join(f"{unit} {seq}" for unit, seq in cycle.batches.items()) or "no new batch"


# ---- Writing down what happened --------------------------------------------------------------

def _start_run(session: Session, env: Environment, reason: str, requested_by: str) -> str:
    # Any run still open at this point was cut off: only one worker runs at a time.
    execute(session, f"update {env.ops}.pipeline_run set status = 'stopped', finished_at = {NOW} "
                     "where status = 'running'")
    execute(session, f"update {env.ops}.step_run set status = 'failed', finished_at = {NOW}, "
                     "message = 'The run was cut off.' where status = 'running'")
    count = query(session, f"select count(*) as n from {env.ops}.pipeline_run")[0]["n"]
    run_id = f"RUN-{int(count) + 1:04d}"
    execute(session, f"insert into {env.ops}.pipeline_run (run_id, reason, requested_by, status, started_at) "
                     f"select ?, ?, ?, 'running', {NOW}", run_id, reason, requested_by)
    return run_id


def _finish_run(session: Session, env: Environment, run_id: str) -> None:
    steps = query(session, f"select project, status from {env.ops}.step_run where run_id = ? order by step_no", run_id)
    failed = [s["project"] for s in steps if s["status"] != "success"]
    count = f"{len(steps)} step{'s' if len(steps) > 1 else ''}"
    message = (f"Did not succeed: {', '.join(failed)}." if failed
               else f"{count} succeeded." if steps else "Nothing new to process.")
    execute(session, f"update {env.ops}.pipeline_run set status = ?, message = ?, finished_at = {NOW} "
                     "where run_id = ?", "failed" if failed else "success" if steps else "nothing", message, run_id)


def _start_step(session: Session, env: Environment, run_id: str, step_no: int, project: str, batches: str) -> str:
    step_id = f"{run_id}/{step_no:02d}"
    execute(session, f"insert into {env.ops}.step_run (step_id, run_id, step_no, project, status, batches, started_at) "
                     f"select ?, ?, ?, ?, 'running', ?, {NOW}", step_id, run_id, step_no, project, batches)
    return step_id


def _finish_step(session: Session, env: Environment, step_id: str, status: str, message: str) -> None:
    execute(session, f"update {env.ops}.step_run set status = ?, message = ?, finished_at = {NOW} where step_id = ?",
            status, message, step_id)
