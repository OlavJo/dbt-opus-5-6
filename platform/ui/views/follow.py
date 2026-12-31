"""Follow one record from the landed rows, through its history in Silver, to the Gold tables that use it."""

import pandas as pd
import streamlit as st

from common import DEMO, current_state, fetch, interfaces, show_table
from dbt_framework.core.interface import PublishedModel
from dbt_framework.core.model import SourceTable, SourceUnit
from dbt_framework.core.model_draft import HOUSEKEEPING


def entities() -> dict[str, PublishedModel]:
    """Silver entities that keep history. These are the ones worth following."""
    silver = next(i for i in interfaces() if i.project == "silver")
    names = {m.name for m in silver.models}
    return {m.name: m for m in silver.models if f"{m.name}_history" in names}


def landed_tables(key: tuple[str, ...]) -> list[tuple[SourceUnit, SourceTable]]:
    """Bronze tables with the same key as the entity."""
    return [(unit, table) for unit in current_state().units for table in unit.tables if table.key == key]


def condition(key: tuple[str, ...]) -> str:
    return " and ".join(f"{column}::varchar = ?" for column in key)


def show_bronze(key: tuple[str, ...], values: tuple[str, ...]) -> None:
    for unit, table in landed_tables(key):
        rows = fetch(f"select _batch_seq as batch, * exclude (_batch_seq, _row_no, _extracted_at, _loaded_at), "
                     f"_row_no, _extracted_at, _loaded_at "
                     f"from {unit.database}.{unit.schema}.{table.table} where {condition(key)} "
                     "order by _batch_seq, _row_no", *values)
        if len(rows):
            st.markdown(f"**{unit.unit}.{table.table}** · {table.load_pattern.replace('_', ' ')}")
            show_table(rows)


def show_history(entity: PublishedModel, values: tuple[str, ...]) -> None:
    rows = fetch(f"select * from {DEMO.database('silver')}.published.{entity.name}_history "
                 f"where {condition(entity.key)} order by version_no", *values)
    st.markdown(f"{len(rows)} version{'s' if len(rows) != 1 else ''}. {changes_in_words(entity, rows)}")
    first = ["version_no", "valid_from", "valid_to"]
    show_table(rows[first + [c for c in rows.columns if c not in first and not c.endswith("_version_id")]])


def changes_in_words(entity: PublishedModel, rows: pd.DataFrame) -> str:
    """What made each new version, so nobody has to compare rows by eye."""
    attributes = [c.name for c in entity.columns
                  if c.name not in (*entity.key, *HOUSEKEEPING)]
    sentences = []
    for before, after in zip(rows.to_dict("records"), rows.to_dict("records")[1:], strict=False):
        changed = [c for c in attributes if c in after and str(before[c]) != str(after[c])]
        what = "it was deleted" if after["is_deleted"] else f"{', '.join(changed)} changed"
        sentences.append(f"In version {after['version_no']} {what}.")
    return " ".join(sentences)


def show_gold(key: tuple[str, ...], values: tuple[str, ...]) -> None:
    found = False
    for interface in interfaces():
        for model in interface.models:
            if interface.project == "silver" or not set(key) <= {c.name for c in model.columns}:
                continue
            if model.name.upper() not in built_tables(interface.project):
                continue
            rows = fetch(f"select * from {DEMO.database(interface.project)}.published.{model.name} "
                         f"where {condition(key)}", *values)
            if len(rows):
                found = True
                st.markdown(f"**{interface.project}.{model.name}**")
                show_table(rows)
    if not found:
        st.caption("No Gold table shows this record by its key.")


def built_tables(project: str) -> set[str]:
    rows = fetch(f"select table_name from {DEMO.database(project)}.information_schema.tables "
                 "where table_schema = 'PUBLISHED'")
    return set(rows["table_name"]) if len(rows) else set()


st.title("Follow a record")
st.write("The quickest way to understand the framework: pick one record and see what happened to it at each layer.")
if "CUSTOMER_HISTORY" not in built_tables("silver"):
    st.info("Silver has not been built yet.")
    st.page_link("views/simulator.py", label="Deliver the first simulated load", icon=":material/science:")
    st.stop()

choices = entities()
left, right = st.columns(2)
entity = choices[left.selectbox("Entity", list(choices), index=list(choices).index("customer"))]
# The record with the most history comes first, because it has the most to show.
keys = fetch(f"select {', '.join(k + '::varchar as ' + k for k in entity.key)} "
             f"from {DEMO.database('silver')}.published.{entity.name}_history "
             f"group by {', '.join(entity.key)} order by count(*) desc, {', '.join(entity.key)}")
record = right.selectbox("Record", list(keys.itertuples(index=False, name=None)), format_func=" / ".join)
st.subheader("1. Bronze: every row that landed")
show_bronze(entity.key, record)
st.subheader("2. Silver: its history")
show_history(entity, record)
st.subheader("3. Gold: where it is used now")
show_gold(entity.key, record)
