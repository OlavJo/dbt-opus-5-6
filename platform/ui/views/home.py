"""Is everything all right, and if not, where do I look?"""

import streamlit as st

from common import (
    DEMO,
    SEVERITY_STYLE,
    current_state,
    fetch,
    is_busy,
    open_items,
    request,
    severity_badge,
    show_progress,
    status_badge,
    when,
)
from dbt_framework.core.model import AttentionItem, PlatformState
from dbt_framework.core.planner import has_work

NODE_COLOURS = {"success": "#CDE8DC", "failed": "#F6C9C4", "blocked": "#FBE3BF", "held": "#F6C9C4",
                "late": "#FBE3BF", "never": "#E6E8EB",
                "changed": "#D6E4F5"}


def headline(items: tuple[AttentionItem, ...], has_data: bool) -> None:
    urgent = sum(1 for item in items if item.severity == "act")
    if not has_data:
        st.info("Nothing has landed yet. Open the Simulator and deliver the first load to see the framework work.")
        st.page_link("views/simulator.py", label="Open the Simulator", icon=":material/science:")
    elif urgent:
        st.error(f"{urgent} of {len(items)} open items need someone now.", icon=SEVERITY_STYLE["act"][2])
    elif items:
        st.warning(f"Everything is running. {len(items)} open item{'s' if len(items) > 1 else ''} to look at "
                   "when you have time.", icon=":material/info:")
    else:
        st.success("Everything is up to date and nothing needs attention.", icon=":material/check_circle:")


def pipeline_map(state: PlatformState, items: tuple[AttentionItem, ...]) -> str:
    """The flow from source units to Gold, coloured by status. Graphviz text."""
    statuses = project_statuses(state)
    open_keys = {item.key for item in items}
    boxes = [_box(u.unit, u.unit, *_unit_status(u.unit, open_keys, state)) for u in state.units]
    boxes += [_box(p.project, p.title, statuses.get(p.project, "never"),
                   {"success": "up to date", "failed": "failed", "blocked": "waiting",
                    "changed": "changed"}.get(
                       statuses.get(p.project, ""), "never run")) for p in state.projects]
    arrows = [f'"{u.unit}" -> "silver"' for u in state.units]
    arrows += [f'"{source}" -> "{p.project}"' for p in state.projects for source in p.reads_from]
    return ('digraph { rankdir=LR; bgcolor="transparent"; nodesep=0.25; ranksep=0.7; '
            'node [shape=box style="rounded,filled" fontname="Helvetica" fontsize=11 color="#8A9299" '
            'margin="0.2,0.1"]; '
            'edge [color="#8A9299" arrowsize=0.7]; ' + "; ".join(boxes + arrows) + "}")


def project_statuses(state: PlatformState) -> dict[str, str]:
    changed = {p.project for p in state.projects if p.is_changed}
    return {s.project: "changed" if s.project in changed and s.status == "success" else s.status
            for s in state.statuses}


def _unit_status(unit: str, open_keys: set[str], state: PlatformState) -> tuple[str, str]:
    if any(key.startswith(f"batch_held/{unit}/") for key in open_keys):
        return "held", "batch held"
    if f"unit_late/{unit}" in open_keys:
        return "late", "late"
    batches = [v.batch_seq for v in state.verdicts if v.unit == unit]
    return ("success", f"batch {max(batches)} arrived") if batches else ("never", "nothing landed")


def _box(name: str, title: str, status: str, text: str) -> str:
    return f'"{name}" [label="{title}\\n{text}" fillcolor="{NODE_COLOURS[status]}" fontcolor="#1D2327"]'


def most_urgent(items: tuple[AttentionItem, ...]) -> None:
    for item in items[:3]:
        st.markdown(f"{severity_badge(item.severity)} **{item.title}.** {item.what_happened}")
    if items:
        st.page_link("views/attention.py", label=f"See all {len(items)} and what to do about them",
                     icon=":material/arrow_forward:")


def project_list(state: PlatformState) -> None:
    last_runs = fetch(f"select project, max(finished_at) as finished_at from {DEMO.ops}.step_run "
                      "where status = 'success' group by project")
    finished = dict(zip(last_runs["project"], last_runs["finished_at"], strict=True)) if len(last_runs) else {}
    statuses = project_statuses(state)
    for project in state.projects:
        name, status, last = st.columns([5, 2, 2], vertical_alignment="center")
        name.markdown(f"**{project.title}** · {project.purpose}  \n:gray[Owner: {project.owner}]")
        status.markdown(status_badge(statuses.get(project.project, "never")))
        last.caption(f"Last good run: {when(finished.get(project.project)) or 'none'}")


state = current_state()
items = open_items()

title, button = st.columns([4, 1], vertical_alignment="bottom")
title.title("dbt framework")
if button.button("Run the pipeline", icon=":material/play_arrow:", width="stretch",
                 disabled=is_busy() or not has_work(state),
                 help="Processes batches that have landed, builds projects that changed, and retries those that failed."
                 if has_work(state) else "Off, because there is nothing to do: no batch is waiting to be read, and "
                 "every project is up to date."):
    request("run_pipeline")

show_progress()
headline(items, has_data=bool(state.verdicts))
st.graphviz_chart(pipeline_map(state, items), width="stretch")
most_urgent(items)
st.subheader("Projects")
project_list(state)
