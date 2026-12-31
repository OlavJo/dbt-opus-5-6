"""Play the source systems, one day at a time."""

import streamlit as st

from common import DEMO, confirm_button, fetch, get_session, open_requests, request, show_progress
from dbt_framework.shell.database import query
from dbt_framework.shell.simulator import last_load
from dbt_framework.simulation.generated import load
from dbt_framework.simulation.scenario import Load, scripted_loads


def name_of(number: int) -> str:
    return f"Load {number}: {load(number).title}"


def describe(simulated: Load) -> None:
    st.write(simulated.story)
    for action in simulated.operator:
        st.markdown(f":material/person: The operator chooses to {action.action.replace('_', ' ')} "
                    f"`{action.item_key}`. {action.reason}")
    st.markdown("What to look at:\n" + "\n".join(f"- {hint}" for hint in simulated.look_at))


def describe_delivered(number: int) -> None:
    describe(load(number))
    runs = fetch(f"select message from {DEMO.ops}.pipeline_run where reason like ? order by run_id",
                 f"Load {number}:%")
    if len(runs):
        st.caption(f"Pipeline: {runs.iloc[-1]['message']}")


def show_delivered(last: int) -> None:
    """Oldest first, so that the next load follows the latest one. Only the latest is open."""
    st.subheader("Already delivered")
    if last > 1:
        with st.expander("Load 1" if last == 2 else f"Loads 1 to {last - 1}"):
            for number in range(1, last):
                st.markdown(f"**{name_of(number)}**")
                describe_delivered(number)
    with st.expander(name_of(last), expanded=True):
        describe_delivered(last)


def offer_next(number: int, is_busy: bool) -> None:
    with st.container(border=True):
        st.caption("Next")
        st.markdown(f"**{name_of(number)}**")
        describe(load(number))
        if st.button(f"Deliver load {number} and run the pipeline", type="primary", disabled=is_busy,
                     icon=":material/play_arrow:"):
            request("next_load")


def show_arriving(number: int) -> None:
    with st.container(border=True):
        st.caption("Being delivered")
        st.markdown(f"**{name_of(number)}**")
        describe(load(number))
        show_progress()


delivered = last_load(get_session(), DEMO)
requests = open_requests()

title, start_again = st.columns([2, 1], vertical_alignment="center")
title.title("Simulator")
with start_again:
    confirm_button("Start again from the beginning",
                   "This empties the landing, Silver and Gold tables of the DEMO environment, and its run history. "
                   "Projects stay registered.", lambda: request("reset_simulation"),
                   icon=":material/restart_alt:", disabled=bool(requests) or not delivered, width="stretch")
st.write("Tussock Outdoor Co is a made-up shop with three source systems. "
         f"The first {len(scripted_loads())} loads tell a story in which something new happens every day. After that, "
         "ordinary days are generated for as long as you like. Every load is the same each time you play it.")

if any(r["kind"] == "next_load" for r in requests):
    # The load counts as delivered once it has landed, while the pipeline is still working on it.
    has_landed = bool(query(get_session(), f"select 1 as x from {DEMO.ops}.pipeline_run "
                                           "where status = 'running' and reason like 'Load %'"))
    arriving = delivered if has_landed else delivered + 1
    if arriving > 1:
        show_delivered(arriving - 1)
    show_arriving(arriving)
else:
    show_progress()
    if delivered:
        show_delivered(delivered)
    offer_next(delivered + 1, is_busy=bool(requests))
