"""The regression test: play the simulated loads and compare what happens with what should happen.

It runs the same pipeline code as every other run. Expectations sit beside each load in
simulation/loads/. After the last scripted load, every published table is compared in full with
simulation/expected/.
"""

from dataclasses import dataclass
from pathlib import Path

from snowflake.snowpark import Session

from ..resources import read_all
from ..simulation.scenario import Load, scripted_loads
from .database import Environment, execute, insert, query
from .dbt_runner import DbtRunner
from .decisions import open_items
from .pipeline import NOW, run_pipeline
from .simulator import deliver_next_load, reset
from .state import read_project_statuses, read_projects

EXPECTED = "simulation/expected"
FACT_QUERIES = {
    "net_sales": "select sum(net_sales)::number(12,2)::varchar as fact from {gold_sales}.published.daily_sales",
    "customers_with_loyalty":
        "select count(*)::varchar as fact from {gold_sales}.published.dim_customer where loyalty_tier is not null",
    "rejected_rows": "select count(*)::varchar as fact from {silver}.quality.rejected_rows",
}


@dataclass(frozen=True)
class Check:
    load_number: int
    name: str
    expected: str
    actual: str

    @property
    def passed(self) -> bool:
        return self.expected == self.actual


def run_regression(session: Session, env: Environment, dbt: DbtRunner, extra_loads: int = 2,
                   keep_request: str = "") -> tuple[Check, ...]:
    """Every scripted load, then a few generated ones. Empties the environment first."""
    reset(session, env, keep_request)
    execute(session, f"delete from {env.ops}.regression_check")
    scripted = len(scripted_loads())
    checks = check_nothing_to_do(session, env, dbt, 0, "Run before anything has landed")
    _save(session, env, checks)
    for number in range(1, scripted + extra_loads + 1):
        load = deliver_next_load(session, env)
        run_pipeline(session, env, dbt, f"Load {number}: {load.title}", "Regression test")
        new = check_load(session, env, load)
        if number == scripted:
            new += (*check_after_deployment(session, env, dbt, number),
                    *check_published_tables(session, env),
                    *check_nothing_to_do(session, env, dbt, number, "Run again with nothing new"))
        _save(session, env, new)
        checks += new
    return checks


def check_load(session: Session, env: Environment, load: Load) -> tuple[Check, ...]:
    """Compare one load's outcome with the expect block in its file."""
    statuses = {s.project: s.status for s in read_project_statuses(session, env)}
    attention = sorted(item.key for item in open_items(session, env))
    facts = load.expect.get("facts", {})
    return (
        *(Check(load.number, f"{project} ends as", status, statuses.get(project, "not run"))
          for project, status in load.expect["projects"].items()),
        Check(load.number, "needs attention", _lines(sorted(load.expect["attention"])), _lines(attention)),
        *(check for name, value in facts.items() for check in _check_fact(session, env, load.number, name, value)),
    )


def check_published_tables(session: Session, env: Environment) -> tuple[Check, ...]:
    """Every row of every published table, after the last scripted load."""
    return tuple(
        Check(len(scripted_loads()), f"{project} matches the expected file",
              expected.strip(), published_text(session, env, project).strip())
        for file, expected in read_all(EXPECTED, ".txt").items() if (project := file.removesuffix(".txt"))
    )


def check_nothing_to_do(session: Session, env: Environment, dbt: DbtRunner, number: int,
                        reason: str) -> tuple[Check, ...]:
    """A run with nothing new must not run any project."""
    run_id = run_pipeline(session, env, dbt, reason, "Regression test")
    steps = query(session, f"select count(*) as n from {env.ops}.step_run where run_id = ?", run_id)[0]["n"]
    return (Check(number, "steps when nothing is new", "0", str(steps)),)


def check_after_deployment(session: Session, env: Environment, dbt: DbtRunner, number: int) -> tuple[Check, ...]:
    """A new version of the code is built on the data already read. The published rows are compared after this."""
    execute(session, f"update {env.registry}.project set deployed_at = {NOW}")
    run_id = run_pipeline(session, env, dbt, "Run after a deployment", "Regression test")
    steps = query(session, f"select project, status from {env.ops}.step_run where run_id = ? order by project", run_id)
    expected = "\n".join(f"{p.project} success" for p in sorted(read_projects(session, env), key=lambda p: p.project))
    return (Check(number, "every project is built after a deployment", expected,
                  "\n".join(f"{s['project']} {s['status']}" for s in steps)),)


def write_expected_files(session: Session, env: Environment) -> None:
    """Accept the current tables as correct. Review the difference in the pull request."""
    folder = Path(__file__).parents[1] / EXPECTED
    folder.mkdir(exist_ok=True)
    for project in read_projects(session, env):
        text = published_text(session, env, project.project)
        (folder / f"{project.project}.txt").write_text(text, encoding="utf-8")


def published_text(session: Session, env: Environment, project: str) -> str:
    """All published tables of a project as readable text. Columns that differ from run to run are left out."""
    models = query(session, f"select model from {env.registry}.published_model where project = ? order by model",
                   project)
    return "\n\n".join(_table_text(session, env, project, m["model"]) for m in models) + "\n"


def _table_text(session: Session, env: Environment, project: str, model: str) -> str:
    columns = [r["column_name"] for r in query(
        session, f"select column_name from {env.registry}.published_column where project = ? and model = ? "
                 "order by position", project, model) if not _depends_on_the_run(r["column_name"])]
    rows = query(session, f"select {', '.join(columns)} from {env.database(project)}.published.{model}")
    lines = sorted(" | ".join(_cell(row[c]) for c in columns) for row in rows)
    return "\n".join([f"## {model}", " | ".join(columns), *lines])


def _depends_on_the_run(column: str) -> bool:
    return column.endswith("_version_id") or column in ("step_id", "loaded_at")


def _cell(value: object) -> str:
    return "" if value is None else str(value)


def _check_fact(session: Session, env: Environment, number: int, name: str, expected: object) -> tuple[Check, ...]:
    if name == "stock_on_hand":
        rows = query(session, "select sku, units_on_hand "
                              f"from {env.database('gold_inventory')}.published.stock_on_hand")
        actual = {r["sku"]: int(r["units_on_hand"]) for r in rows}
        return (Check(number, "stock on hand", _pairs(expected), _pairs(actual)),)
    if name == "versions":
        return tuple(Check(number, f"versions of {record}", str(count), str(_count(session, env, record, "_history")))
                     for record, count in expected.items())
    if name == "deleted":
        return tuple(Check(number, f"{record} is flagged deleted", "1",
                           str(_count(session, env, record, "", " and is_deleted"))) for record in expected)
    databases = {p.project: env.database(p.project) for p in read_projects(session, env)}
    actual = query(session, FACT_QUERIES[name].format(**databases))[0]["fact"]
    wanted = f"{expected:.2f}" if isinstance(expected, float) else str(expected)
    return (Check(number, name.replace("_", " "), wanted, actual),)


def _count(session: Session, env: Environment, record: str, suffix: str, condition: str = "") -> int:
    """How many rows Silver has for a record written as 'entity key'."""
    entity, key = record.split()
    key_column = query(session, f"select key_columns from {env.registry}.published_model where model = ?",
                       entity)[0]["key_columns"]
    rows = query(session, f"select count(*) as n from {env.database('silver')}.published.{entity}{suffix} "
                          f"where {key_column} = ?{condition}", key)
    return int(rows[0]["n"])


def _pairs(values: dict) -> str:
    return ", ".join(f"{k} {v}" for k, v in sorted(values.items()))


def _lines(values: list[str]) -> str:
    return "\n".join(values) or "nothing"


def _save(session: Session, env: Environment, checks: tuple[Check, ...]) -> None:
    now = query(session, "select current_timestamp()::timestamp_ntz as now")[0]["now"]
    insert(session, f"{env.ops}.regression_check", [
        {"run_at": now, "load_number": c.load_number, "check_name": c.name, "expected": c.expected,
         "actual": c.actual, "passed": c.passed} for c in checks])
