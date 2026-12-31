"""Does the framework still do what it should? Replays every scripted load and checks the outcome."""

import streamlit as st

from common import REGRESSION, get_session, is_busy, request, show_progress, when
from dbt_framework.shell.database import query

st.title("Regression test")
st.write("Replays the simulated loads in a separate environment, CI, so your demo data is not touched. "
         "After each load it compares statuses, open items and key figures with what the load file expects. "
         "After the last scripted load it compares every published row.")
busy = is_busy(REGRESSION)
if st.button("Run the regression test", type="primary", disabled=busy, icon=":material/play_arrow:"):
    request("run_regression", REGRESSION)
if busy:
    st.info("The test is running. It takes about 20 minutes in Snowflake. Results appear below load by load: "
            "refresh the page to see more.")
    show_progress(REGRESSION)

checks = query(get_session(), f"select * from {REGRESSION.ops}.regression_check order by load_number, check_name")
if not checks:
    st.caption("No results yet.")
    st.stop()
failed = [c for c in checks if not c["passed"]]
finished = when(max(c["run_at"] for c in checks))
if failed:
    st.error(f"{len(failed)} of {len(checks)} checks failed. Last result: {finished}.", icon=":material/error:")
else:
    st.success(f"All {len(checks)} checks passed. Last result: {finished}.", icon=":material/check_circle:")
for number in sorted({c["load_number"] for c in checks}):
    of_load = [c for c in checks if c["load_number"] == number]
    wrong = [c for c in of_load if not c["passed"]]
    name = f"Load {number}" if number else "Before the first load"
    with st.expander(f"{name}: {len(of_load) - len(wrong)} of {len(of_load)} passed", expanded=bool(wrong)):
        for check in wrong:
            st.markdown(f":red[:material/error:] **{check['check_name']}**")
            expected, actual = st.columns(2)
            expected.caption("Expected")
            expected.code(check["expected"], language="text")
            actual.caption("Actual")
            actual.code(check["actual"], language="text")
        st.markdown("\n".join(f"- :green[:material/check:] {c['check_name']}" for c in of_load if c["passed"]))
