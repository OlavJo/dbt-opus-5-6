"""What every page shares: the connection, the current state, and how a status looks."""

import os
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st
from snowflake.snowpark import Session

from dbt_framework.core.attention import needs_attention
from dbt_framework.core.interface import Interface
from dbt_framework.core.model import AttentionItem, PlatformState
from dbt_framework.shell.database import Environment, query
from dbt_framework.shell.onboarding import read_interfaces
from dbt_framework.shell.state import read_state
from dbt_framework.shell.worker import REQUEST_NAMES, submit, wake_task

DEMO = Environment("DEMO")
REGRESSION = Environment("CI")
IS_OFFLINE = os.environ.get("FRAMEWORK_OFFLINE") == "1"

# One word, one colour and one icon per status, used the same way on every page.
STATUS_STYLE = {
    "success": ("Up to date", "green", ":material/check_circle:"),
    "done": ("Done", "green", ":material/check_circle:"),
    "failed": ("Failed", "red", ":material/error:"),
    "blocked": ("Waiting for another project", "orange", ":material/pause_circle:"),
    "running": ("Running", "blue", ":material/progress_activity:"),
    "waiting": ("Waiting", "gray", ":material/schedule:"),
    "stopped": ("Stopped", "red", ":material/error:"),
    "never": ("Never run", "gray", ":material/radio_button_unchecked:"),
    "processed": ("In Silver", "green", ":material/check_circle:"),
    "ready": ("Ready", "blue", ":material/schedule:"),
    "held": ("Held", "red", ":material/front_hand:"),
    "skipped": ("Skipped", "gray", ":material/skip_next:"),
}
SEVERITY_STYLE = {
    "act": ("Act now", "red", ":material/error:"),
    "check": ("Check soon", "orange", ":material/warning:"),
    "note": ("For information", "blue", ":material/info:"),
}


@st.cache_resource
def get_session() -> Session:
    if IS_OFFLINE:
        from offline import start_offline_platform
        return start_offline_platform()
    from snowflake.snowpark.context import get_active_session
    return get_active_session()


def viewer() -> str:
    """Who is using the app, for the record of decisions."""
    if IS_OFFLINE:
        return "Offline user"
    return st.user.get("user_name") or st.user.get("email") or "Unknown user"


@st.cache_data(ttl=20, show_spinner="Reading the current state")
def current_state() -> PlatformState:
    return read_state(get_session(), DEMO)


def open_items() -> tuple[AttentionItem, ...]:
    return needs_attention(current_state())


@st.cache_data(ttl=60, show_spinner=False)
def interfaces() -> tuple[Interface, ...]:
    return read_interfaces(get_session(), DEMO)


@st.cache_data(ttl=10, show_spinner=False)
def fetch(sql: str, *params: object) -> pd.DataFrame:
    """Rows for display, with readable column names left as they are in Snowflake."""
    return pd.DataFrame(query(get_session(), sql, *params))


def refresh() -> None:
    st.cache_data.clear()


def request(kind: str, environment: Environment = DEMO, **arguments: str) -> None:
    """Ask the worker to do something, then draw the page again so that it shows the progress."""
    wake = _wake_offline if IS_OFFLINE else wake_task
    submit(get_session(), environment, wake, kind, viewer(), **arguments)
    refresh()
    st.rerun()


def _wake_offline(session: Session, environment: Environment) -> None:
    from offline import run_worker
    with st.spinner("Running on this machine. This takes up to a minute."):
        run_worker(session, environment)


def is_busy(environment: Environment = DEMO) -> bool:
    return bool(open_requests(environment))


def open_requests(environment: Environment = DEMO) -> list[dict]:
    """What the worker is doing and what waits for it, oldest first."""
    return query(get_session(), f"select kind, status from {environment.ops}.run_request "
                                "where status in ('waiting', 'running') order by requested_at")


def show_progress(environment: Environment = DEMO) -> None:
    """What the worker is doing, step by step. Place it where the user asked for the work."""
    if is_busy(environment):
        _progress(environment)


@st.fragment(run_every=3)
def _progress(environment: Environment) -> None:
    requests = open_requests(environment)
    if not requests:
        refresh()
        st.rerun(scope="app")
    steps = query(get_session(), "select r.reason, s.project, s.status, s.batches, "
                                 "datediff(second, s.started_at, s.finished_at) as seconds "
                                 f"from {environment.ops}.pipeline_run r left join {environment.ops}.step_run s "
                                 "on s.run_id = r.run_id where r.status = 'running' order by s.step_no")
    label = steps[0]["reason"] if steps else REQUEST_NAMES[requests[0]["kind"]]
    # Not a "with" block: leaving one marks the work as complete.
    box = st.status(f"Running: {label}", expanded=True)
    if requests[0]["status"] == "waiting":
        box.write("Waiting for the worker to start. This takes a few seconds.")
    elif not steps:
        box.write("Preparing.")
    for step in steps:
        if step["project"]:
            box.markdown(_step_line(step))


def _step_line(step: dict) -> str:
    batches = f" · reads {step['batches']}" if step["batches"] else ""
    seconds = f" · {step['seconds']} s" if step["seconds"] is not None else ""
    status = "done" if step["status"] == "success" else step["status"]
    return f"{status_badge(status)} {step['project']}{batches}{seconds}"


def offer_environment_status() -> None:
    with st.sidebar:
        _worker_status()


@st.fragment(run_every=5)
def _worker_status() -> None:
    """A small status that refreshes itself, and the page once when the work ends."""
    requests = open_requests(DEMO)
    if not requests:
        st.caption("Nothing is running.")
        if st.session_state.pop("was_busy", False):
            refresh()
            st.rerun(scope="app")
        return
    st.session_state["was_busy"] = True
    current = requests[0]
    steps = query(get_session(), f"select project from {DEMO.ops}.step_run where status = 'running'")
    detail = f"building {steps[0]['project']}" if steps else current["status"]
    st.info(f"{REQUEST_NAMES[current['kind']]}: {detail}", icon=":material/progress_activity:")


# ---- Showing things --------------------------------------------------------------------------

def status_badge(status: str) -> str:
    text, colour, icon = STATUS_STYLE.get(status, (status, "gray", ":material/help:"))
    return f":{colour}-badge[{icon} {text}]"


def severity_badge(severity: str) -> str:
    text, colour, icon = SEVERITY_STYLE[severity]
    return f":{colour}-badge[{icon} {text}]"


def show_table(rows: pd.DataFrame, empty_message: str = "No rows.") -> None:
    if rows.empty:
        st.caption(empty_message)
    else:
        st.dataframe(rows, hide_index=True, width="stretch")


def when(moment: datetime | None) -> str:
    return "" if moment is None or pd.isna(moment) else f"{moment:%d %b %Y %H:%M}"


def runbook_text(name: str) -> str:
    """Runbooks are copied into the app when it is deployed. On a laptop they are read from docs/."""
    here = Path(__file__).parent
    folder = here / "runbooks" if (here / "runbooks").exists() else here.parents[1] / "docs" / "runbooks"
    return (folder / f"{name}.md").read_text(encoding="utf-8")


def confirm_button(label: str, question: str, action: Callable[[], None], **options: object) -> None:
    """A button that asks once more before it does something hard to undo."""
    with st.popover(label, **options):
        st.write(question)
        if st.button("Yes, go ahead", key=f"confirm {label}", type="primary"):
            action()
