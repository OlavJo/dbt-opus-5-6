"""The whole platform on one machine, without a Snowflake account.

fakesnow is an open source stand-in that speaks the Snowflake protocol and runs the SQL in DuckDB.
dbt and the framework connect to it exactly as they would to Snowflake. It has no roles, tasks,
Streamlit or dbt project objects, so those are only exercised in a real account.
"""

import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import snowflake.connector
import yaml
from snowflake.snowpark import Session

from ..resources import read_all
from ..simulation.units import LANDING_PLACES
from .database import Environment, execute, run_script
from .dbt_runner import DbtRunner, dbt_on_this_machine
from .projects import REPOS_FOLDER, compile_project, project_folders
from .registration import register_compiled

HOST = "127.0.0.1"


@contextmanager
def emulator(port: int | None = None) -> Iterator[int]:
    """A local Snowflake stand-in that stops when the block ends."""
    port = port or _free_port()
    server = subprocess.Popen([str(Path(sys.executable).parent / "fakesnow"), "-s", "-p", str(port), "--host", HOST],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        _wait_until_open(port)
        yield port
    finally:
        server.terminate()
        server.wait(timeout=10)


def connect(port: int) -> Session:
    snowflake.connector.paramstyle = "qmark"
    connection = snowflake.connector.connect(**_connection(port), network_timeout=20, login_timeout=20)
    return Session.builder.configs({"connection": connection}).create()


def prepare(session: Session, env: Environment) -> None:
    """Create the databases and control tables, and register every project in repos/."""
    projects = [compile_project(folder) for folder in project_folders()]
    names = ["CONTROL", "SANDBOX", *(p.database for p in LANDING_PLACES), *(p.name for p in projects)]
    for name in names:
        execute(session, f"create database if not exists {env.database(name)}")
    run_script(session, read_all("sql")["control_tables.sql"], env=env.name)
    for project in projects:
        register_compiled(session, env, project)


def offline_dbt(env: Environment, port: int, folder: Path) -> DbtRunner:
    """dbt pointed at the emulator, using the same targets as the deployed projects."""
    profiles = {}
    for project in project_folders():
        content = yaml.safe_load((project / "profiles.yml").read_text(encoding="utf-8"))
        for output in content[project.name]["outputs"].values():
            output.update(_connection(port) | {"threads": 1})
        profiles |= content
    (folder / "profiles.yml").write_text(yaml.safe_dump(profiles), encoding="utf-8")
    return dbt_on_this_machine(env, REPOS_FOLDER, folder)


def _connection(port: int) -> dict:
    return {"account": "fakesnow", "user": "offline", "password": "offline", "host": HOST, "port": port,
            "protocol": "http"}


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind((HOST, 0))
        return probe.getsockname()[1]


def _wait_until_open(port: int, seconds: int = 30) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            socket.create_connection((HOST, port), timeout=1).close()
            return
        except OSError:
            time.sleep(0.2)
    raise RuntimeError("The local Snowflake stand-in did not start.")
