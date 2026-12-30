"""Run the UI on a laptop: a local Snowflake stand-in, prepared once and kept while the app runs."""

import atexit
import tempfile
from pathlib import Path

import streamlit as st
from snowflake.snowpark import Session

from dbt_framework.shell.database import Environment
from dbt_framework.shell.offline import connect, emulator, offline_dbt, prepare
from dbt_framework.shell.worker import work_through_requests


@st.cache_resource
def _platform() -> tuple[Session, int, Path]:
    server = emulator()
    port = server.__enter__()
    atexit.register(server.__exit__, None, None, None)
    session = connect(port)
    for name in ("DEMO", "CI"):
        prepare(session, Environment(name))
    return session, port, Path(tempfile.mkdtemp())


def start_offline_platform() -> Session:
    return _platform()[0]


def run_worker(session: Session, environment: Environment) -> None:
    _, port, folder = _platform()
    work_through_requests(session, environment, offline_dbt(environment, port, folder))
