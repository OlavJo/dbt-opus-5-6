"""Everything that needs a person: what happened, what it means, and what to do."""

import streamlit as st

from common import (
    DEMO,
    fetch,
    get_session,
    open_items,
    refresh,
    request,
    runbook_text,
    severity_badge,
    show_progress,
    show_table,
    viewer,
    when,
)
from dbt_framework.core.agent_brief import brief_for
from dbt_framework.core.model import AttentionItem
from dbt_framework.shell.database import query
from dbt_framework.shell.decisions import record_action

DECISIONS = {
    "accept_batch": ("Accept the batch as it is", "Silver will read it in the next run."),
    "skip_batch": ("Skip the batch", "Silver will never read it. Later batches carry on without it."),
    "acknowledge": ("Acknowledge", "The item closes. It opens again if the same thing happens to other rows."),
}


def show_item(item: AttentionItem) -> None:
    with st.container(border=True):
        st.markdown(f"{severity_badge(item.severity)} **{item.title}**")
        happened, effect, to_do = st.columns(3)
        happened.markdown(f":gray[What happened]  \n{item.what_happened}")
        effect.markdown(f":gray[What it means]  \n{item.effect}")
        to_do.markdown(f":gray[What to do]  \n{item.what_to_do}")
        st.caption(f"Owner: {item.owner}")
        buttons = st.columns(4)
        with buttons[0]:
            offer_decision(item)
        with buttons[1], st.popover("Runbook", icon=":material/menu_book:", width="stretch"):
            st.markdown(runbook_text(item.runbook))
        with buttons[2], st.popover("Brief an agent", icon=":material/smart_toy:", width="stretch"):
            st.write("Copy this into Claude Code or another coding agent, opened on the repository.")
            st.code(brief_for(item, DEMO.name), language="markdown", wrap_lines=True)
        with buttons[3]:
            offer_failing_rows(item)


def offer_decision(item: AttentionItem) -> None:
    """Restart buttons act at once. Decisions about data ask for a reason first."""
    if "run_pipeline" in item.actions and st.button("Run again", key=item.key, width="stretch"):
        request("run_pipeline")
    if "run_project" in item.actions and st.button("Run again", key=item.key, width="stretch"):
        request("run_project", project=item.key.split("/")[1])
    choices = [action for action in item.actions if action in DECISIONS]
    if not choices:
        return
    with st.popover("Decide", icon=":material/gavel:", width="stretch"), st.form(item.key, border=False):
        action = st.radio("Decision", choices, format_func=lambda a: DECISIONS[a][0],
                          captions=[DECISIONS[a][1] for a in choices])
        reason = st.text_input("Reason", help="Kept as the record of this decision.")
        if st.form_submit_button("Record the decision", type="primary"):
            if not reason.strip():
                st.error("Give a reason. It is kept as the record of this decision.")
                return
            record_action(get_session(), DEMO, item, action, viewer(), reason)
            refresh()
            if action == "acknowledge":
                st.rerun()
            request("run_pipeline")


def offer_failing_rows(item: AttentionItem) -> None:
    if item.key.startswith("rejected_rows/"):
        _, unit, table = item.key.split("/")
        sql = (f"select batch_seq, row_no, row_key, rejection_reason from {DEMO.database('silver')}.quality."
               "rejected_rows where unit = ? and table_name = ? and not is_corrected order by batch_seq, row_no")
        parameters = (unit, table)
    elif item.failing_rows_sql:
        sql, parameters = item.failing_rows_sql, ()
    else:
        return
    with st.popover("Show the rows", icon=":material/table_rows:", width="stretch"):
        show_table(fetch(sql, *parameters))
        if item.failing_rows_sql:
            st.caption("The check that found them:")
            st.code(sql.strip(), language="sql")


def decision_history() -> None:
    rows = query(get_session(), f"select * from {DEMO.ops}.operator_action order by acted_at desc limit 50")
    for row in rows:
        st.markdown(f"**{DECISIONS[row['action']][0]}** · {row['item_key']} · {row['reason']}  \n"
                    f":gray[{row['actor']}, {when(row['acted_at'])}]")
    if not rows:
        st.caption("No decisions yet.")


st.title("Needs attention")
st.write("This list is worked out from the current state. An item goes away by itself when its cause is gone.")
show_progress()
items = open_items()
if not items:
    st.success("Nothing needs attention.", icon=":material/check_circle:")
for open_item in items:
    show_item(open_item)
with st.expander("Decisions people have made"):
    decision_history()
