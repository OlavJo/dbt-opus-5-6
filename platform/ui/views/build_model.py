"""From a question to a tested table: choose the data, shape the columns, save it in a Gold project."""

import streamlit as st
from snowflake.snowpark.exceptions import SnowparkSQLException

from common import (
    DEMO,
    IS_OFFLINE,
    current_state,
    fetch,
    forget_request,
    interfaces,
    open_page_with,
    request,
    request_result,
    show_progress,
    show_table,
    snowflake_types,
)
from dbt_framework.core.gold_scaffold import (
    NewProject,
    WrittenModel,
    layer_for,
    problems_with,
    problems_with_model,
    projects_that_can_hold,
    write_model,
)
from dbt_framework.core.interface import PublishedColumn
from dbt_framework.core.model import CROSS_DOMAIN, Project
from dbt_framework.core.model_draft import (
    CALCULATIONS,
    OWN_FORMULA,
    Calculation,
    Draft,
    calculations_offered,
    columns_for,
    columns_offered,
    describe_draft,
    draft_query,
    find_model,
    keep_choice,
    moments_in,
    problems_with_draft,
    related_models,
    runnable,
    tables_read,
)
from dbt_framework.shell.onboarding import (
    as_zip,
    current_model,
    model_request,
    project_file_set,
    to_request,
)

# Keys that start with "keep." survive a visit to another page. See keep_choices in common.py.
MAIN, RELATED, MOMENT = "keep.main", "keep.related", "keep.moment"
COLUMNS, SUMMARY = "keep.columns", "keep.summary"
OFFERED = "columns_offered"        # what COLUMNS was last chosen from
CALCULATION_IDS = "calculation_ids"
SAVED = "saved_draft"              # what was last sent to the worker: project, model, files
TODAY = "(today)"
NEW, EXISTING, FILES = "A new Gold project", "A Gold project that exists", "Nowhere yet, only give me the files"


# ---- 1. Which rows ---------------------------------------------------------------------------

def choose_tables() -> tuple[str, tuple[str, ...], str]:
    names = [f"{i.project}.{m.name}" for i in interfaces() for m in i.models]
    if st.session_state.get(MAIN) not in names:
        st.session_state[MAIN] = "silver.order_line" if "silver.order_line" in names else names[0]
    left, right = st.columns([4, 1], vertical_alignment="bottom")
    main = left.selectbox("One row for each row of", names, key=MAIN)
    if right.button("Look it up", icon=":material/menu_book:", width="stretch",
                    help="Open this table in the Catalogue. Your choices here are kept."):
        open_page_with("views/catalogue.py", catalogue_table=tuple(main.split(".")))
    st.caption(find_model(interfaces(), main).description)
    offered = related_models(interfaces(), main)
    st.session_state[RELATED] = [name for name in st.session_state.get(RELATED, []) if name in offered]
    related = st.multiselect("Add columns from", offered, key=RELATED,
                             help="Only tables whose key is in your main table are listed, so no row is repeated.")
    moments = [TODAY, *moments_in(interfaces(), main)]
    if not any(name.endswith("_history") for name in related) or len(moments) == 1:
        return main, tuple(related), ""
    if st.session_state.get(MOMENT) not in moments:
        st.session_state[MOMENT] = TODAY
    moment = st.selectbox("Show history as it was at", moments, key=MOMENT)
    return main, tuple(related), "" if moment == TODAY else moment


# ---- 2. Which columns ------------------------------------------------------------------------

def choose_columns(main: str, related: tuple[str, ...]) -> tuple[bool, tuple[str, ...], tuple[Calculation, ...]]:
    offered = columns_offered(interfaces(), main, related)
    st.session_state[COLUMNS] = list(keep_choice(
        tuple(st.session_state.get(COLUMNS, ())), tuple(st.session_state.get(OFFERED, ())), offered))
    st.session_state[OFFERED] = tuple(offered)
    is_summary = st.toggle("Summarise: add rows together", key=SUMMARY,
                           help="For example, one row for each product with the total quantity.")
    label = "One row for each combination of" if is_summary else "Columns to keep"
    columns = st.multiselect(label, list(offered), key=COLUMNS, format_func=_column_name,
                             help="Loading details, such as batch_seq, are in the list too.")
    if is_summary and len(columns) > 3:
        st.caption("Keep only what you want to count by. Every column here splits the totals further.")
        st.button("Clear the columns", on_click=lambda: st.session_state.update({COLUMNS: []}))
    return is_summary, tuple(columns), ask_calculations(offered, calculations_offered(is_summary))


def ask_calculations(offered: dict[str, PublishedColumn], kinds: tuple[str, ...]) -> tuple[Calculation, ...]:
    """One line for each calculation. Each line has an id, so removing one leaves the others alone."""
    ids = st.session_state.setdefault(CALCULATION_IDS, [])
    asked = tuple(ask_calculation(number, offered, kinds) for number in ids)
    if ids and len(kinds) == 1:
        st.caption("To total, count or average, switch on Summarise.")
    if st.button("Add a calculation", icon=":material/add:"):
        st.session_state[CALCULATION_IDS] = [*ids, max(ids, default=0) + 1]
        st.rerun()
    return asked


def ask_calculation(number: int, offered: dict[str, PublishedColumn], kinds: tuple[str, ...]) -> Calculation:
    key = f"keep.calculation.{number}"
    if st.session_state.get(f"{key}.kind") not in kinds:
        st.session_state[f"{key}.kind"] = kinds[0]
    kind_box, of_box, name_box, remove_box = st.columns([3, 4, 3, 1], vertical_alignment="bottom")
    kind = kind_box.selectbox("Calculate", kinds, format_func=lambda k: CALCULATIONS[k][1],
                              key=f"{key}.kind")
    if kind == OWN_FORMULA:
        of = of_box.text_input("Formula", key=f"{key}.formula",
                               placeholder="order_line.quantity * order_line.unit_price",
                               help="Any Snowflake expression on the tables above. Write table.column.")
    else:
        columns = columns_for(kind, offered) or tuple(offered)
        if st.session_state.get(f"{key}.column") not in columns:
            st.session_state[f"{key}.column"] = columns[0]
        of = of_box.selectbox("Of", columns, key=f"{key}.column", format_func=_column_name)
    name = name_box.text_input("Call it", key=f"{key}.name", placeholder="total_quantity")
    if remove_box.button("", icon=":material/delete:", key=f"remove {number}", help="Remove this calculation"):
        st.session_state[CALCULATION_IDS] = [i for i in st.session_state[CALCULATION_IDS] if i != number]
        st.rerun()
    return Calculation(name.strip(), kind, of)


def _column_name(qualified: str) -> str:
    """The table is left out on screen, because names in one draft never repeat."""
    return qualified.split(".")[1]


def show_draft(sql: str) -> dict[str, str]:
    """The result as it would be now. Returns the type of each column, or nothing when it does not run."""
    query = runnable(sql, DEMO.database)
    result, code = st.tabs(["Result", "SQL"])
    with code:
        st.code(sql, language="sql")
    with result:
        try:
            types = snowflake_types(query)
            show_table(fetch(f"{query}\nlimit 50"), "The query runs and finds no rows.")
        except SnowparkSQLException as error:
            st.error("Snowflake cannot run this yet. If a table does not exist, run the pipeline first. "
                     "Otherwise, check your formulas.")
            st.code(error.message, language="text", wrap_lines=True)
            return {}
    st.caption("The first 50 rows.")
    return types


# ---- 3. Where to save ------------------------------------------------------------------------

def ask_model(draft: Draft, sql: str, types: dict[str, str]) -> WrittenModel:
    left, right = st.columns([1, 2])
    name = left.text_input("Table name", key="keep.name", placeholder="order_line_details")
    description = right.text_input("What is it for?", key="keep.description",
                                   placeholder="One sentence for the people who will use it.")
    return write_model(describe_draft(interfaces(), draft, name.strip(), description.strip(), types), sql,
                       draft.is_summary)


def ask_project(written: WrittenModel) -> NewProject:
    left, right = st.columns(2)
    name = left.text_input("Project name", key="keep.project", placeholder="gold_customer_care",
                           help="Starts with gold_. It becomes the repository and database name.")
    title = right.text_input("Title", key="keep.title", placeholder="Customer care")
    owner = left.text_input("Owner", key="keep.owner", placeholder="Team responsible for it")
    purpose = right.text_input("Purpose", key="keep.purpose", placeholder="Which questions does it answer?")
    layer = layer_for(written.sql)
    if layer == CROSS_DOMAIN:
        st.caption("This becomes a cross-domain project, because it reads other Gold projects.")
    reads_from = tuple(sorted({project for project, _ in tables_read(written.sql)}))
    project = Project(name.strip(), layer, title.strip(), owner.strip(), purpose.strip(), reads_from)
    return NewProject(project, tuple(i for i in interfaces() if i.project in reads_from), written)


def offer_new_project(written: WrittenModel) -> None:
    new = ask_project(written)
    problems = problems_with(new, current_state().projects)
    if still_needed(problems):
        return
    offer_save("Create the project and build it", "create_project", to_request(new), new.project.project, written,
               project_file_set(new))


def offer_existing_project(written: WrittenModel) -> None:
    projects = {p.project: p for p in projects_that_can_hold(written.sql, current_state().projects)}
    if not projects:
        st.info("No project reads all of these tables. Create a new one.")
        return
    if st.session_state.get("keep.existing") not in projects:
        st.session_state["keep.existing"] = next(iter(projects))
    name = st.selectbox("Project", list(projects), key="keep.existing",
                        help="Only projects that already read every table you use.")
    current = current_model(interfaces(), name, written.name)
    readers = fetch(f"select distinct project from {DEMO.registry}.model_read where reads_project = ? "
                    "and reads_model = ?", name, written.name)
    problems = problems_with_model(written, projects[name], current, tuple(readers["project"]) if len(readers) else ())
    if still_needed(problems):
        return
    if current:
        st.warning(f"{name} already has a table {written.name}. Saving replaces it.")
    st.caption("If this project has a repository, add the files there too. The next deployment from the "
               "repository removes what it does not know.")
    offer_save("Replace the table and build it" if current else "Add the table and build it", "save_model",
               {"project": name} | model_request(written), name, written, written.files)


def offer_files(written: WrittenModel) -> None:
    st.write("Put both files in the project's repository and open a pull request.")
    st.download_button("Download the files", as_zip(written.files, written.name or "model"),
                       f"{written.name or 'model'}.zip", "application/zip", icon=":material/download:")
    for path, content in written.files.items():
        with st.expander(path):
            st.code(content, language="sql" if path.endswith("sql") else "yaml")


def still_needed(problems: tuple[str, ...]) -> bool:
    if problems:
        st.caption("Still needed: " + " ".join(problems))
    return bool(problems)


def offer_save(label: str, kind: str, arguments: dict[str, str], project: str, written: WrittenModel,
               files: dict[str, str]) -> None:
    if st.button(label, type="primary", icon=":material/add_box:", disabled=IS_OFFLINE,
                 help="Needs Snowflake" if IS_OFFLINE else None):
        st.session_state[SAVED] = {"project": project, "model": written.name, "files": files}
        request(kind, **arguments)


# ---- After saving ----------------------------------------------------------------------------

def show_saved(saved: dict) -> None:
    """What became of the draft: progress, then the table itself or what went wrong."""
    result = request_result()
    if result["status"] in ("waiting", "running"):
        show_progress()
        return
    step = fetch(f"select status, message from {DEMO.ops}.step_run where run_id = ? and project = ?",
                 result["message"], saved["project"])
    if result["status"] == "failed":
        st.error(f"Nothing was saved. {result['message']}", icon=":material/error:")
    elif step.empty:
        st.info(f"{saved['project']}.{saved['model']} is saved. It is built as soon as the data it reads has "
                "been loaded.", icon=":material/schedule:")
    elif step.iloc[0]["status"] == "success":
        show_built(saved, result["message"])
    else:
        st.error(f"{saved['project']}.{saved['model']} is saved, but the build did not succeed. Needs attention "
                 "says why. You can change the draft and save it again.", icon=":material/error:")
        st.code(step.iloc[0]["message"], language="text", wrap_lines=True)
        if st.button("Open Needs attention", icon=":material/notifications:"):
            st.switch_page("views/attention.py")
    if st.button("Change it or build another", icon=":material/edit:"):
        forget_request()
        del st.session_state[SAVED]
        st.rerun()


def show_built(saved: dict, run_id: str) -> None:
    table = f"{DEMO.database(saved['project'])}.PUBLISHED.{saved['model'].upper()}"
    rows = fetch(f"select count(*) as n from {table}").iloc[0]["n"]
    checks = fetch(f"select count(*) as n from {DEMO.ops}.node_result n join {DEMO.ops}.step_run s "
                   "on s.step_id = n.step_id where s.run_id = ? and n.project = ? and n.attached_to = ? "
                   "and n.resource_type = 'test' and n.status = 'pass'",
                   run_id, saved["project"], saved["model"]).iloc[0]["n"]
    st.success(f"**{saved['project']}.{saved['model']} is ready.** It has {rows} row{'s' if rows != 1 else ''}, "
               f"and {checks} check{'s' if checks != 1 else ''} passed. Every pipeline run keeps it up to date.",
               icon=":material/check_circle:")
    st.caption(f"In Snowflake it is {table}.")
    show_table(fetch(f"select * from {table} limit 20"))
    catalogue, run, files = st.columns(3)
    if catalogue.button("Open it in the Catalogue", icon=":material/menu_book:", width="stretch"):
        open_page_with("views/catalogue.py", catalogue_table=(saved["project"], saved["model"]))
    if run.button("See the run", icon=":material/play_circle:", width="stretch"):
        open_page_with("views/runs.py", run_to_show=run_id)
    files.download_button("Download the dbt files", as_zip(saved["files"], saved["project"]),
                          f"{saved['project']}.zip", "application/zip", icon=":material/download:", width="stretch",
                          help="Put them in the project's repository, which becomes the master copy.")


st.title("Build a model")
st.write("Turn Silver tables into a table that answers a question. You make the choices, and the framework writes "
         "the dbt model, its description and its checks.")
st.subheader("1. Choose the data")
main_table, related_tables, as_at_moment = choose_tables()
st.subheader("2. Shape the columns")
summary, kept, calculated = choose_columns(main_table, related_tables)
the_draft = Draft(main_table, related_tables, as_at_moment, kept, calculated, summary)
draft_problems = problems_with_draft(interfaces(), the_draft)
column_types = {}
if not still_needed(draft_problems):
    draft_sql = draft_query(interfaces(), the_draft)
    column_types = show_draft(draft_sql)
st.subheader("3. Save it")
if SAVED in st.session_state and request_result():
    show_saved(st.session_state[SAVED])
elif not column_types:
    st.caption("First make the draft run.")
else:
    model = ask_model(the_draft, draft_sql, column_types)
    where = st.radio("Where does it belong?", [NEW, EXISTING, FILES], key="keep.where", horizontal=True)
    {NEW: offer_new_project, EXISTING: offer_existing_project, FILES: offer_files}[where](model)
