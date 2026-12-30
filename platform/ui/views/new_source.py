"""Bring a landed table into Silver: choose it, say what its columns mean, and get the files for a pull request."""

import pandas as pd
import streamlit as st

from common import current_state, fetch, get_session, show_table
from dbt_framework.core.model import SourceUnit
from dbt_framework.core.source_scaffold import (
    LOAD_PATTERNS,
    ColumnSpec,
    TableSpec,
    generate_source_files,
    problems_with,
    source_table_yml,
)
from dbt_framework.shell.database import tables_in
from dbt_framework.shell.onboarding import as_zip

TYPES = ["varchar", "number(38,0)", "number(12,2)", "boolean", "timestamp_ntz", "date"]
PATTERN_HELP = {
    "change_records": "Inserts, updates and deletes, each marked I, U or D.",
    "full_copy": "The whole table every time. A missing row means it was deleted.",
    "append_only": "New rows only. Existing rows never change.",
}


@st.cache_data(ttl=60, show_spinner=False)
def landed_tables(database: str, schema: str) -> dict[str, tuple[str, ...]]:
    found = tables_in(get_session(), database)
    return {table.lower(): columns for (in_schema, table), columns in found.items() if in_schema == schema.upper()}


def guess_type(values: pd.Series) -> str:
    """A starting point only: the engineer confirms it."""
    present = values.dropna().astype(str)
    if present.empty:
        return "varchar"
    if present.str.fullmatch(r"-?\d{1,18}").all() and not present.str.match(r"0\d").any():
        return "number(38,0)"
    if present.str.fullmatch(r"-?\d+\.\d{1,2}").all():
        return "number(12,2)"
    if present.str.lower().isin(["true", "false"]).all():
        return "boolean"
    if present.str.fullmatch(r"\d{4}-\d\d-\d\d").all():
        return "date"
    return "timestamp_ntz" if present.str.match(r"\d{4}-\d\d-\d\d[ T]\d\d:\d\d").all() else "varchar"


def ask_columns(columns: tuple[str, ...], sample: pd.DataFrame) -> tuple[ColumnSpec, ...]:
    start = pd.DataFrame([{"name": c, "key": i == 0, "type": guess_type(sample[c]), "description": ""}
                          for i, c in enumerate(columns)])
    edited = st.data_editor(start, hide_index=True, width="stretch", disabled=["name"], column_config={
        "name": "Column", "key": st.column_config.CheckboxColumn("Key", help="Together these identify a row."),
        "type": st.column_config.SelectboxColumn("Type", options=TYPES, required=True),
        "description": st.column_config.TextColumn("What it means", width="large"),
    })
    return tuple(ColumnSpec(r.name, r.type, r.description or "", bool(r.key))
                 for r in edited.itertuples(index=False))


def missing_descriptions(spec: TableSpec) -> tuple[str, ...]:
    empty = [c.name for c in spec.columns if not c.description.strip()]
    return (f"Describe {', '.join(empty)}.",) if empty else ()


def choose_unit(units: tuple[SourceUnit, ...]) -> SourceUnit:
    name = st.selectbox("Unit", [u.unit for u in units], index=len(units) - 1)
    return next(u for u in units if u.unit == name)


st.title("New source table")
st.write("Silver changes go through a pull request, because every Gold project depends on it. "
         "This page writes the files. An engineer reviews them and adds anything the pattern does not cover.")
unit = choose_unit(current_state().units)
known = {t.table for t in unit.tables}
tables = landed_tables(unit.database, unit.schema)
new_tables = [t for t in tables if t not in known]
if not new_tables:
    st.info(f"Silver already reads every table that {unit.unit} has landed.")
    st.stop()

table = st.selectbox("Landed table that Silver does not read yet", new_tables)
business = tuple(c for c in tables[table] if not c.startswith("_"))
sample = fetch(f"select {', '.join(business)} from {unit.database}.{unit.schema}.{table} limit 20")
show_table(sample)
left, right = st.columns(2)
entity = left.text_input("Name in Silver", table, help="Singular and in business language, such as sales_order.")
pattern = right.selectbox("How it is delivered", LOAD_PATTERNS, index=LOAD_PATTERNS.index("full_copy"),
                          format_func=lambda p: p.replace("_", " "))
right.caption(PATTERN_HELP[pattern])
description = st.text_input("What one row is", placeholder="A company that supplies the warehouse.")
spec = TableSpec(unit.unit, table, entity, pattern, description.strip(), ask_columns(business, sample))
problems = (*problems_with(spec), *(() if spec.description else ("Say what one row is.",)), *missing_descriptions(spec))
if problems:
    st.caption("Still needed: " + " ".join(problems))
    st.stop()

files = generate_source_files(spec)
st.download_button("Download the files", as_zip(files, "silver"), f"silver_{entity}.zip", "application/zip",
                   type="primary", icon=":material/download:")
chosen = st.selectbox("File", list(files))
st.code(files[chosen], language="yaml" if chosen.endswith("yml") else "sql")
st.markdown(f"**Then make two small edits by hand**\n\n"
            f"1. Add this under `tables:` in `models/staging/{unit.unit}/_{unit.unit}_sources.yml`:")
st.code(source_table_yml(spec), language="yaml")
st.markdown("2. Add this line to the list in `models/quality/rejected_rows.sql`:")
st.code(f"('{unit.unit}', '{table}', [{', '.join(repr(k) for k in spec.key)}]),", language="python")
st.write("Continue with the runbook: docs/runbooks/onboard-source-table.md.")
