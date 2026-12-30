"""Play the source systems, one day at a time."""

import streamlit as st

from common import DEMO, confirm_button, fetch, get_session, is_busy, request
from dbt_framework.shell.simulator import last_load
from dbt_framework.simulation.generated import load
from dbt_framework.simulation.scenario import Load, scripted_loads


def describe(simulated: Load) -> None:
    st.markdown(f"**Load {simulated.number}: {simulated.title}**")
    st.write(simulated.story)
    for action in simulated.operator:
        st.markdown(f":material/person: The operator chooses to {action.action.replace('_', ' ')} "
                    f"`{action.item_key}`. {action.reason}")
    st.markdown("What to look at:\n" + "\n".join(f"- {hint}" for hint in simulated.look_at))


st.title("Simulator")
st.write("Tussock Outdoor Co is a made-up shop with three source systems. "
         f"The first {len(scripted_loads())} loads tell a story in which something new happens every day. After that, "
         "ordinary days are generated for as long as you like. Every load is the same each time you play it.")
delivered = last_load(get_session(), DEMO)
busy = is_busy()
upcoming = load(delivered + 1)

with st.container(border=True):
    st.caption("Next")
    describe(upcoming)
    if st.button(f"Deliver load {upcoming.number} and run the pipeline", type="primary", disabled=busy,
                 icon=":material/play_arrow:"):
        request("next_load")
        st.rerun()

if delivered:
    st.subheader("Already delivered")
    for number in range(delivered, 0, -1):
        with st.expander(f"Load {number}: {load(number).title}", expanded=number == delivered):
            describe(load(number))
            rows = fetch(f"select status, message from {DEMO.ops}.pipeline_run where reason like ? order by run_id",
                         f"Load {number}:%")
            if len(rows):
                st.caption(f"Pipeline: {rows.iloc[-1]['message']}")
    confirm_button("Start again from the beginning",
                   "This empties the landing, Silver and Gold tables of the DEMO environment, and its run history. "
                   "Projects stay registered.", lambda: request("reset_simulation"),
                   icon=":material/restart_alt:", disabled=busy)
