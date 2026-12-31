"""Every table you may build on: what it means, what is in it, who uses it and how it is made."""

import streamlit as st

from common import DEMO, current_state, definitions, fetch, interfaces, open_page_with, show_table, status_badge
from dbt_framework.core.definition import ModelDefinition, steps_to
from dbt_framework.core.interface import PublishedModel
from dbt_framework.core.model import Project

CHOSEN = "catalogue_table"  # (project, table)
KIND_IN_WORDS = {
    "table": "Table, rebuilt in full by every run.",
    "incremental": "Table, to which every run adds only what is new.",
    "view": "View, worked out when it is read.",
    "snapshot": "Snapshot. dbt adds a version when a record changes, and never removes one.",
    "ephemeral": "Part of the query of the models that use it.",
}


# ---- Choosing --------------------------------------------------------------------------------

def matching(search: str) -> dict[str, list[PublishedModel]]:
    """Tables by project whose name, description or columns contain the search text."""
    def text(model: PublishedModel) -> str:
        return " ".join([model.name, model.description, *(f"{c.name} {c.description}" for c in model.columns)])
    found = {i.project: [m for m in i.models if search.lower() in text(m).lower()] for i in interfaces()}
    return {project: models for project, models in found.items() if models}


def choose_table(projects: tuple[Project, ...], found: dict[str, list[PublishedModel]], is_search: bool) -> None:
    """Projects that open to their tables. A search opens everything it finds."""
    for project in projects:
        models = found.get(project.project, [])
        if not models:
            continue
        is_open = is_search or st.session_state[CHOSEN][0] == project.project
        with st.expander(f"**{project.title}** · {len(models)}", expanded=is_open), st.container(gap=None):
            for model in models:
                key = (project.project, model.name)
                st.button(model.name, key=f"open {'.'.join(key)}", width="content",
                          type="primary" if key == st.session_state[CHOSEN] else "tertiary",
                          on_click=lambda chosen=key: st.session_state.update({CHOSEN: chosen}))


# ---- One table -------------------------------------------------------------------------------

def show_model(project: Project, model: PublishedModel) -> None:
    title, build = st.columns([3, 2], vertical_alignment="center")
    title.subheader(model.name)
    if build.button("Build on this table", icon=":material/edit_note:", width="stretch"):
        open_page_with("views/build_model.py", **{"keep.main": f"{project.project}.{model.name}"})
    st.write(model.description)
    st.markdown(f"**Project:** {project.title}, owned by {project.owner}  \n"
                f"**Grain:** {model.grain}  \n**Key:** {', '.join(model.key)}")
    if project.layer == "silver" and model.name.endswith("_history"):
        st.info("To see a record as it was at a moment, choose this table under Add columns from on the "
                "Build a model page. It writes the join for you.")
    columns, rows, readers, dbt = st.tabs(["Columns", "Rows", "Used by", "dbt"])
    with columns:
        show_table(fetch(f"select column_name, data_type, description from {DEMO.registry}.published_column "
                         "where project = ? and model = ? order by position", project.project, model.name))
    with rows:
        show_rows(project.project, model.name)
    with readers:
        used_by = fetch(f"select project, model from {DEMO.registry}.model_read "
                        "where reads_project = ? and reads_model = ? order by project, model",
                        project.project, model.name)
        show_table(used_by, "No other project reads this table.")
    with dbt:
        show_dbt(project, model)


def show_rows(project: str, model_name: str) -> None:
    exists = fetch(f"select 1 as found from {DEMO.database(project)}.information_schema.tables "
                   "where table_schema = 'PUBLISHED' and table_name = ?", model_name.upper())
    if exists.empty:
        st.caption("Not built yet. Run the pipeline first.")
        return
    show_table(fetch(f"select * from {DEMO.database(project)}.published.{model_name} limit 200"))


# ---- How it is made --------------------------------------------------------------------------

def show_dbt(project: Project, model: PublishedModel) -> None:
    steps = {step.model: step for step in steps_to(model.name, definitions(project.project))}
    if not steps:
        st.caption("The files of this model were not recorded. Deploy the project again to see them.")
        return
    st.graphviz_chart(lineage(tuple(steps.values())), width="content")
    step = steps[st.selectbox("Show", list(steps), key=f"step of {project.project}.{model.name}",
                              help="The table itself, and every step in this project that leads to it.")]
    contract = "Its columns and types are fixed by a contract: the build stops if they differ." \
        if step.has_contract else "It has no contract, because only this project uses it."
    st.markdown(f"{KIND_IN_WORDS.get(step.kind, step.kind)} {contract}")
    st.markdown("**Checks in the latest run**")
    show_checks(project.project, step.model)
    if step.sql_text:
        st.markdown(f"**{step.sql_path}**")
        st.code(step.sql_text, language="sql")
    if step.yml_text:
        with st.expander(step.yml_path):
            st.code(step.yml_text, language="yaml")
    st.caption("To read the table in a Gold model, write:")
    st.code(f"{{{{ source('{project.project}', '{model.name}') }}}}", language="sql")


def show_checks(project: str, model_name: str) -> None:
    checks = fetch(f"select node_name, status, failures, explanation from {DEMO.ops}.node_result "
                   "where project = ? and attached_to = ? and resource_type = 'test' and step_id = "
                   f"(select max(step_id) from {DEMO.ops}.node_result where project = ?) order by node_name",
                   project, model_name, project)
    if checks.empty:
        st.caption("None ran.")
    for check in checks.itertuples():
        outcome = check.status if check.status in ("pass", "skipped") else "failed"
        found = f" · {check.failures} rows" if check.failures else ""
        st.markdown(f"{status_badge(outcome)} {check.node_name}{found}")
        if check.explanation:
            st.caption(check.explanation)


def lineage(steps: tuple[ModelDefinition, ...]) -> str:
    """The way from the tables a project reads to this one. Graphviz text."""
    own = {step.model for step in steps}
    outside = sorted({parent for step in steps for parent in step.built_from} - own)
    boxes = [f'"{name}" [fillcolor="#E6E8EB"]' for name in outside]
    boxes += [f'"{step.model}" [fillcolor="{"#CDE8DC" if step == steps[0] else "#FFFFFF"}"]' for step in steps]
    arrows = [f'"{parent}" -> "{step.model}"' for step in steps for parent in step.built_from]
    return ('digraph { rankdir=LR; bgcolor="transparent"; nodesep=0.15; ranksep=0.35; node [shape=box '
            'style="rounded,filled" fontname="Helvetica" fontsize=9 color="#8A9299" fontcolor="#1D2327" '
            'height=0.3 margin="0.1,0.04"]; edge [color="#8A9299" arrowsize=0.6]; ' + "; ".join(boxes + arrows) + "}")


st.title("Catalogue")
search_text = st.text_input("Search tables and columns", key="keep.search", placeholder="For example: loyalty")
matches = matching(search_text)
if not matches:
    st.info("No table matches. Try a shorter word.")
    st.stop()
all_projects = {p.project: p for p in current_state().projects}
tables = {(i.project, m.name): m for i in interfaces() for m in i.models}
if st.session_state.get(CHOSEN) not in tables:
    st.session_state[CHOSEN] = ("silver", "customer")
menu, detail = st.columns([1, 3], gap="large")
with menu:
    choose_table(tuple(all_projects.values()), matches, bool(search_text))
with detail:
    chosen_project, chosen_name = st.session_state[CHOSEN]
    show_model(all_projects[chosen_project], tables[chosen_project, chosen_name])
