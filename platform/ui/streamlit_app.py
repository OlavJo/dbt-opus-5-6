"""The dbt framework's user interface. This file only sets up the pages: see views/ for each of them."""

import streamlit as st

from common import offer_environment_status

PAGES = {
    "": [st.Page("views/home.py", title="Home", icon=":material/home:", default=True)],
    "Operate": [
        st.Page("views/attention.py", title="Needs attention", icon=":material/notifications:"),
        st.Page("views/loads.py", title="Loads", icon=":material/move_to_inbox:"),
        st.Page("views/runs.py", title="Runs", icon=":material/play_circle:"),
    ],
    "Develop": [
        st.Page("views/catalogue.py", title="Catalogue", icon=":material/menu_book:"),
        st.Page("views/follow.py", title="Follow a record", icon=":material/route:"),
        st.Page("views/draft_model.py", title="Draft a model", icon=":material/edit_note:"),
        st.Page("views/new_project.py", title="New Gold project", icon=":material/add_box:"),
        st.Page("views/new_source.py", title="New source table", icon=":material/add_link:"),
    ],
    "Learn and test": [
        st.Page("views/guide.py", title="Guided tour", icon=":material/school:"),
        st.Page("views/simulator.py", title="Simulator", icon=":material/science:"),
        st.Page("views/regression.py", title="Regression test", icon=":material/fact_check:"),
    ],
}

st.set_page_config(layout="wide")
page = st.navigation(PAGES)
offer_environment_status()
page.run()
