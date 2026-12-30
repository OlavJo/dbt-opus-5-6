"""Write the first draft of a Gold model, with keys and history joined correctly."""

import re

import streamlit as st

from common import DEMO, fetch, interfaces, show_table
from dbt_framework.core.query_starter import draft_query, moments_in, related_models

SOURCE = re.compile(r"\{\{ source\('(\w+)', '(\w+)'\) \}\}")
AS_AT = re.compile(r"\{\{ as_at\('(\w+)', '([\w.]+)'\) \}\}")


def runnable(sql: str) -> str:
    """The same query with the dbt parts filled in, so it can be previewed here."""
    with_tables = SOURCE.sub(lambda m: f"{DEMO.database(m[1])}.published.{m[2]}", sql)
    return AS_AT.sub(lambda m: f"({m[1]}.valid_from <= {m[2]} or {m[1]}.version_no = 1) "
                               f"and ({m[1]}.valid_to > {m[2]} or {m[1]}.valid_to is null)", with_tables)


st.title("Draft a model")
st.write("Choose the table whose rows you want to keep, then add what you need to know about them. "
         "You get SQL to paste into your project and change.")
available = interfaces()
names = [f"{i.project}.{m.name}" for i in available for m in i.models]
default = names.index("silver.order_line") if "silver.order_line" in names else 0
main = st.selectbox("One row for each row of", names, index=default)
related = st.multiselect("Add columns from", related_models(available, main),
                         help="Only tables whose key is in your main table are listed, so no row is repeated.")
chosen_history = [name for name in related if name.endswith("_history")]
moments = moments_in(available, main)
moment = ""
if chosen_history and moments:
    moment = st.selectbox("Show history as it was at", ["(today)", *moments])
    moment = "" if moment == "(today)" else moment

sql = draft_query(available, main, tuple(related), moment)
st.code(sql, language="sql")
if st.button("Preview 50 rows", icon=":material/visibility:"):
    show_table(fetch(runnable(sql) + "\nlimit 50"))
st.markdown("**Next**\n"
            "1. Save it as `models/published/<name>.sql` in your project. Steps on the way go in `intermediate/`.\n"
            "2. Describe each column in a `.yml` file of the same name. The build stops if the two disagree.\n"
            "3. Try it in the sandbox: `dbt build --target demo_sandbox`.")
