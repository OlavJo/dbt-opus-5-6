"""Two ways to run a dbt project: inside Snowflake, or on the machine in front of you.

Both take the same arguments and return the same answer, so nothing else needs to know which is used.
"""

import json
import os
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from snowflake.snowpark import Session

from .database import Environment, query


@dataclass(frozen=True)
class DbtOutcome:
    succeeded: bool
    message: str


# (project, dbt variables) -> outcome. A project is always built with all its tests.
DbtRunner = Callable[[str, dict], DbtOutcome]


def dbt_in_snowflake(session: Session, env: Environment) -> DbtRunner:
    """Run the project deployed as a dbt project object."""
    def build(project: str, variables: dict) -> DbtOutcome:
        arguments = f"build --target {env.target} --vars '{json.dumps(variables)}'"
        try:
            query(session, f"execute dbt project {env.app}.{project} args = {_literal(arguments)}")
        except Exception as error:  # Snowflake reports a failed dbt run as an error, whatever the cause.
            return DbtOutcome(False, _last_lines(str(error)))
        return DbtOutcome(True, "")
    return build


def dbt_on_this_machine(env: Environment, projects_folder: Path, profiles_folder: Path) -> DbtRunner:
    """Run the project from its folder, for local development and the offline regression test.

    What dbt writes goes beside the profiles, so that two runs on one machine do not share files.
    """
    def build(project: str, variables: dict) -> DbtOutcome:
        return run_dbt(projects_folder / project, profiles_folder, "build", "--target", env.target,
                       "--vars", json.dumps(variables), "--target-path", str(profiles_folder / "target" / project))
    return build


def run_dbt(project_folder: Path, profiles_folder: Path, *arguments: str) -> DbtOutcome:
    finished = subprocess.run(
        [str(Path(sys.executable).parent / "dbt"), "--no-use-colors", *arguments,
         "--project-dir", str(project_folder), "--profiles-dir", str(profiles_folder),
         "--log-path", str(profiles_folder / "logs")],
        capture_output=True, text=True, check=False,
        env=os.environ | {"DBT_SEND_ANONYMOUS_USAGE_STATS": "false"},
    )
    return DbtOutcome(finished.returncode == 0, "" if finished.returncode == 0 else _last_lines(finished.stdout))


def _literal(text: str) -> str:
    """EXECUTE DBT PROJECT accepts no bind variables, so the argument is quoted here."""
    return "'" + text.replace("\\", "\\\\").replace("'", "''") + "'"


def _last_lines(text: str) -> str:
    return text.strip()[-1500:]
