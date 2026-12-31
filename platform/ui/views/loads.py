"""What has landed in Bronze, and what the gate made of it."""

import pandas as pd
import streamlit as st

from common import STATUS_STYLE, current_state, fetch, show_table, status_badge, when
from dbt_framework.core.model import BatchVerdict, SourceUnit

CELL_COLOURS = {"green": "#CDE8DC", "red": "#F6C9C4", "orange": "#FBE3BF", "blue": "#CFE0F5", "gray": "#E6E8EB"}


AUDIT = "_batch_seq, _row_no, _extracted_at, _loaded_at"


def batch_grid(verdicts: tuple[BatchVerdict, ...]) -> None:
    """One row per unit, one column per batch."""
    grid = pd.DataFrame([{"Unit": v.unit, "Batch": v.batch_seq, "State": STATUS_STYLE[v.state][0]} for v in verdicts])
    colours = {STATUS_STYLE[state][0]: CELL_COLOURS[STATUS_STYLE[state][1]] for state in
               ("processed", "ready", "held", "skipped", "waiting")}
    table = grid.pivot(index="Unit", columns="Batch", values="State").fillna("")
    table.columns = [f"Batch {c}" for c in table.columns]
    st.dataframe(table.style.map(
        lambda text: f"background-color: {colours[text]}; color: #1D2327" if text in colours else ""), width="stretch")


def show_batch(unit: SourceUnit, verdict: BatchVerdict) -> None:
    st.markdown(f"{status_badge(verdict.state)} extracted {when(verdict.extracted_at)}. {verdict.reason}")
    for finding in verdict.findings:
        icon = ":material/front_hand:" if finding.is_blocking else ":material/info:"
        (st.error if finding.is_blocking else st.info)(finding.message, icon=icon)
    if not verdict.findings:
        st.caption("All checks passed: complete, right number of rows, right columns, in sequence.")
    control = fetch(f"select table_name, declared_rows, load_status, loaded_at from {unit.database}.load_control.batch "
                    "where batch_seq = ? order by table_name", verdict.batch_seq)
    known = {t.table: t for t in unit.tables}
    for row in control.itertuples():
        pattern = known[row.table_name].load_pattern.replace("_", " ") if row.table_name in known \
            else "not read by Silver"
        st.markdown(f"**{row.table_name}** · {pattern}")
        # Business columns first, then what the loader added to each row.
        show_table(fetch(f"select * exclude ({AUDIT}), {AUDIT} "
                         f"from {unit.database}.{unit.schema}.{row.table_name} where _batch_seq = ? order by _row_no",
                         verdict.batch_seq))


st.title("Loads")
st.write("Each source unit delivers numbered batches. A batch reaches Silver only when it passes every check, "
         "and only after the one before it.")
state = current_state()
if not state.verdicts:
    st.info("Nothing has landed yet.")
    st.page_link("views/simulator.py", label="Deliver the first simulated load", icon=":material/science:")
    st.stop()

batch_grid(state.verdicts)
left, right = st.columns(2)
unit_name = left.selectbox("Unit", [u.unit for u in state.units])
unit = next(u for u in state.units if u.unit == unit_name)
batches = {v.batch_seq: v for v in reversed(state.verdicts) if v.unit == unit_name}
if batches:
    chosen = right.selectbox("Batch", list(batches))
    st.caption(f"{unit.title} Owner: {unit.owner}. Lands in {unit.database}.{unit.schema}.")
    show_batch(unit, batches[chosen])
