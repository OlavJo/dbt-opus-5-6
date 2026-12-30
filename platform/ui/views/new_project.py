"""Set up a new Gold project that works from its first run."""

import streamlit as st

from common import DEMO, IS_OFFLINE, current_state, interfaces, request
from dbt_framework.core.gold_scaffold import LAYERS, NewProject, problems_with
from dbt_framework.core.model import Project
from dbt_framework.shell.onboarding import as_zip, project_file_set, to_request

ASKED_KEY = "project_asked_for"


def ask() -> NewProject:
    existing = current_state().projects
    layer = st.radio("Kind", list(LAYERS), format_func={"gold": "Domain", "cross_domain": "Cross-domain"}.get,
                     captions=list(LAYERS.values()), horizontal=True)
    left, right = st.columns(2)
    name = left.text_input("Name", "gold_", help="Starts with gold_. It becomes the repository and database name.")
    title = right.text_input("Title", placeholder="Customer care")
    owner = left.text_input("Owner", placeholder="Team responsible for it")
    purpose = right.text_input("Purpose", placeholder="One sentence: which questions does it answer?")
    allowed = ["silver"] if layer == "gold" else [p.project for p in existing if p.layer != "cross_domain"]
    reads_from = ("silver",) if layer == "gold" else tuple(st.multiselect("Reads from", allowed))
    offered = tuple(i for i in interfaces() if i.project in reads_from)
    tables = [f"{i.project}.{m.name}" for i in offered for m in i.models]
    starts_from = left.selectbox("First model starts from", tables or ["(choose what it reads first)"])
    first = right.text_input("Name of the first model", "my_first_model")
    return NewProject(Project(name, layer, title, owner, purpose, reads_from), offered, starts_from, first)


def show_progress(name: str) -> None:
    """After the request: first the wait, then where the new project is."""
    if name in {p.project for p in current_state().projects}:
        st.success(f"{name} is live in {DEMO.database(name)}. Every pipeline run builds it from now on.",
                   icon=":material/check_circle:")
    else:
        st.info(f"{name} is being created and built. The sidebar shows progress, and Runs shows the result.",
                icon=":material/progress_activity:")
    st.write("Next, download the files and unpack them into a new repository. From then on the repository is the "
             "master copy, and its pipeline deploys each change.")


st.title("New Gold project")
st.write("You get a complete dbt project with one working model, so you start by changing something that runs.")
new = ask()
problems = problems_with(new, current_state().projects)
was_asked = bool(new.project.project) and st.session_state.get(ASKED_KEY) == new.project.project
if was_asked:
    show_progress(new.project.project)
elif problems:
    st.caption("Still needed: " + " ".join(problems))
    st.stop()

files = project_file_set(new)
create, download = st.columns(2)
download.download_button("Download the files", as_zip(files, new.project.project), f"{new.project.project}.zip",
                         "application/zip", icon=":material/download:", width="stretch")
if not was_asked and create.button("Create it in Snowflake", type="primary", icon=":material/add_box:",
                                   width="stretch", disabled=IS_OFFLINE,
                                   help="Needs Snowflake" if IS_OFFLINE else None):
    request("create_project", **to_request(new))
    st.session_state[ASKED_KEY] = new.project.project
    st.rerun()

st.subheader("What it contains")
chosen = st.selectbox("File", list(files), index=list(files).index(f"models/published/{new.first_model}.sql"))
st.code(files[chosen], language={"sql": "sql", "yml": "yaml", "md": "markdown"}.get(chosen.rsplit(".", 1)[-1]))
