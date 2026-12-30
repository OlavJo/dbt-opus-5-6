"""Every table you may build on, what it means, and who already uses it."""

import streamlit as st

from common import DEMO, current_state, fetch, interfaces, show_table


def show_model(project: str, model_name: str) -> None:
    interface = next(i for i in interfaces() if i.project == project)
    model = next(m for m in interface.models if m.name == model_name)
    st.subheader(model.name)
    st.write(model.description)
    st.markdown(f"**Grain:** {model.grain}  \n**Key:** {', '.join(model.key)}")
    if project == "silver" and model.name.endswith("_history"):
        st.info("To see a record as it was at a moment, join with `as_at`. The Draft a model page writes it for you.")
    columns, rows, readers = st.tabs(["Columns", "Rows", "Used by"])
    with columns:
        show_table(fetch(f"select column_name, data_type, description from {DEMO.registry}.published_column "
                         "where project = ? and model = ? order by position", project, model_name))
    with rows:
        show_rows(project, model_name)
    with readers:
        used_by = fetch(f"select project, model from {DEMO.registry}.model_read "
                        "where reads_project = ? and reads_model = ? order by project, model", project, model_name)
        show_table(used_by, "No other project reads this table.")
    st.caption("In a Gold model, write:")
    st.code(f"{{{{ source('{project}', '{model_name}') }}}}", language="sql")


def show_rows(project: str, model_name: str) -> None:
    exists = fetch(f"select 1 as found from {DEMO.database(project)}.information_schema.tables "
                   "where table_schema = 'PUBLISHED' and table_name = ?", model_name.upper())
    if exists.empty:
        st.caption("Not built yet. Run the pipeline first.")
        return
    show_table(fetch(f"select * from {DEMO.database(project)}.published.{model_name} limit 200"))


st.title("Catalogue")
projects = {p.project: p for p in current_state().projects}
search = st.text_input("Search tables and columns", placeholder="For example: loyalty")
matches = {
    (i.project, m.name): f"{m.name} · {projects[i.project].title}"
    for i in interfaces() for m in i.models
    if search.lower() in " ".join([m.name, m.description, *(c.name + " " + c.description for c in m.columns)]).lower()
}
if not matches:
    st.info("No table matches. Try a shorter word.")
    st.stop()
order = sorted(matches, key=lambda key: (key[0] != "silver", key))
chosen = st.selectbox(f"{len(matches)} tables", order, format_func=matches.get)
show_model(*chosen)
