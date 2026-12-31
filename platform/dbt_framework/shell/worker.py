"""Work through requests from the UI, one at a time, oldest first.

The UI never runs dbt itself. It writes a request and wakes the worker, so a closed browser does not
stop a run, two people cannot start two runs at once, and everything that happened is on record.
"""

import json
import uuid
from collections.abc import Callable

from snowflake.snowpark import Session

from .database import Environment, execute, query
from .dbt_runner import DbtRunner, dbt_in_snowflake
from .onboarding import create_project, save_model
from .pipeline import NOW, run_pipeline
from .regression import run_regression
from .simulator import deliver_next_load, reset

# Wakes the worker for an environment after a request has been written.
WakeWorker = Callable[[Session, Environment], None]

REQUEST_NAMES = {
    "run_pipeline": "Run the pipeline",
    "run_project": "Run one project",
    "create_project": "Create a Gold project",
    "save_model": "Save a table in a Gold project",
    "next_load": "Deliver the next simulated load",
    "reset_simulation": "Reset the simulation",
    "run_regression": "Run the regression test",
}


def submit(session: Session, env: Environment, wake: WakeWorker, kind: str, requested_by: str,
           **arguments: str) -> str:
    """Write a request and wake the worker. Returns the request's id."""
    if kind not in REQUEST_NAMES:
        raise ValueError(f"Unknown request: {kind}")
    request_id = uuid.uuid4().hex[:12]
    execute(session, f"insert into {env.ops}.run_request "
                     "(request_id, kind, arguments, requested_by, status, requested_at) "
                     f"select ?, ?, ?, ?, 'waiting', {NOW}", request_id, kind, json.dumps(arguments), requested_by)
    wake(session, env)
    return request_id


def wake_task(session: Session, env: Environment) -> None:
    execute(session, f"execute task {env.app}.worker")


def run_in_snowflake(session: Session, environment: str) -> str:
    """Entry point of the RUN_WORKER procedure, which the WORKER task calls on schedule or on demand."""
    env = Environment(environment)
    dbt = dbt_in_snowflake(session, env)
    handled = work_through_requests(session, env, dbt)
    if handled == 0:
        run_pipeline(session, env, dbt, "Daily run", "Schedule")
    return f"{handled} requests handled"


def work_through_requests(session: Session, env: Environment, dbt: DbtRunner) -> int:
    """Handle every waiting request. One that fails is recorded and does not stop the next."""
    # Only one worker runs at a time, so a request still running was cut off.
    execute(session, f"update {env.ops}.run_request set status = 'failed', message = 'It was cut off.', "
                     f"finished_at = {NOW} where status = 'running'")
    handled = 0
    while waiting := query(session, f"select * from {env.ops}.run_request where status = 'waiting' "
                                    "order by requested_at, request_id limit 1"):
        request = waiting[0]
        execute(session, f"update {env.ops}.run_request set status = 'running' where request_id = ?",
                request["request_id"])
        status, message = _try(session, env, dbt, request)
        execute(session, f"update {env.ops}.run_request set status = ?, message = ?, finished_at = {NOW} "
                         "where request_id = ?", status, message, request["request_id"])
        handled += 1
    return handled


def _try(session: Session, env: Environment, dbt: DbtRunner, request: dict) -> tuple[str, str]:
    """The outer boundary: whatever goes wrong is reported in the UI instead of being lost in a log."""
    try:
        return "done", _handle(session, env, dbt, request)
    except Exception as error:
        return "failed", f"{type(error).__name__}: {error}"[:2000]


def _handle(session: Session, env: Environment, dbt: DbtRunner, request: dict) -> str:
    kind, by = request["kind"], request["requested_by"]
    arguments = json.loads(request["arguments"] or "{}")
    if kind == "run_pipeline":
        return run_pipeline(session, env, dbt, "Started by hand", by)
    if kind == "run_project":
        project = arguments["project"]
        return run_pipeline(session, env, dbt, f"Run {project}", by, force=project)
    if kind == "create_project":
        create_project(session, env, arguments)
        return run_pipeline(session, env, dbt, f"First run of {arguments['project']}", by, force=arguments["project"])
    if kind == "save_model":
        save_model(session, env, arguments)
        return run_pipeline(session, env, dbt, f"First run of {arguments['project']}.{arguments['model']}", by,
                            force=arguments["project"])
    if kind == "next_load":
        load = deliver_next_load(session, env)
        return run_pipeline(session, env, dbt, f"Load {load.number}: {load.title}", by)
    if kind == "reset_simulation":
        reset(session, env, keep_request=request["request_id"])
        return "The simulation is back to before load 1."
    checks = run_regression(session, env, dbt, keep_request=request["request_id"])
    failed = sum(1 for check in checks if not check.passed)
    return f"{len(checks) - failed} of {len(checks)} checks passed."
