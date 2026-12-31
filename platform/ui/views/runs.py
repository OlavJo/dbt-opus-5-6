"""What ran, when, and how each step ended."""

import streamlit as st

from common import DEMO, fetch, get_session, request, show_progress, show_table, status_badge, when
from dbt_framework.shell.database import query


def show_run(run: dict) -> None:
    st.markdown(f"{status_badge(run['status'])} **{run['run_id']}** · {run['reason']}")
    st.caption(f"Started by {run['requested_by']}, {when(run['started_at'])}. {run['message'] or ''}")
    steps = query(get_session(), "select *, datediff(second, started_at, finished_at) as seconds "
                                 f"from {DEMO.ops}.step_run where run_id = ? order by step_no", run["run_id"])
    for step in steps:
        show_step(step)
    if not steps:
        st.caption("No project had anything to do.")


def show_step(step: dict) -> None:
    label = f"{step['step_no']}. {step['project']}"
    batches = f" · reads {step['batches']}" if step["batches"] else ""
    seconds = f" · {step['seconds']} s" if step["seconds"] is not None else ""
    with st.expander(f"{status_badge(step['status'])} {label}{batches}{seconds}", expanded=step["status"] == "failed"):
        nodes = fetch("select node_name, resource_type, status, failures, message, explanation, execution_seconds "
                      f"from {DEMO.ops}.node_result where step_id = ? order by "
                      "iff(status in ('error', 'fail', 'warn'), 0, 1), recorded_at, node_name", step["step_id"])
        if len(nodes):
            show_table(nodes)
        if step["message"]:
            st.caption("What dbt reported")
            st.code(step["message"], language="text", wrap_lines=True)
        if step["project"] != "silver" and st.button("Run this project again", key=step["step_id"]):
            request("run_project", project=step["project"])


st.title("Runs")
st.write("One run brings everything up to date: Silver once per outstanding batch, then each Gold project "
         "that reads something new.")
show_progress()
runs = query(get_session(), f"select * from {DEMO.ops}.pipeline_run order by run_id desc limit 50")
problems = query(get_session(), f"select kind, message, requested_at from {DEMO.ops}.run_request "
                                "where status = 'failed' order by requested_at desc limit 3")
for problem in problems:
    st.error(f"A request from {when(problem['requested_at'])} could not be carried out. {problem['message']}")
if not runs:
    st.info("Nothing has run yet.")
    st.stop()
labels = {r["run_id"]: f"{r['run_id']} · {r['reason']} · {r['status']}" for r in runs}
selected = st.selectbox("Run", list(labels), format_func=labels.get)
show_run(next(r for r in runs if r["run_id"] == selected))
