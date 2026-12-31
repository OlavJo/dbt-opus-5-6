"""Ten minutes to understand the framework, using the simulated loads."""

import streamlit as st

st.title("Guided tour")
st.write("Ten minutes, no code. Afterwards you know where data comes from, what each layer does, and where to look "
         "when something is wrong.")

st.graphviz_chart("""digraph { rankdir=LR; bgcolor="transparent"; ranksep=0.6;
  node [shape=box style="rounded,filled" fillcolor="#E6E8EB" fontcolor="#1D2327" fontname="Helvetica" fontsize=11
        color="#8A9299" margin="0.2,0.12"];
  edge [color="#8A9299" fontcolor="#8A9299" fontname="Helvetica" fontsize=9];
  bronze [label="Bronze\\nas the source sent it"]; gate [label="Gate\\nis the batch fit to read?"];
  silver [label="Silver\\nclean, typed, with history\\nno business rules"];
  gold [label="Gold domain projects\\nbusiness rules"]; cross [label="Cross-domain projects\\ncombine domains"];
  bronze -> gate -> silver -> gold -> cross; }""", width="stretch")

STEPS = [
    ("Deliver load 1", "Open the Simulator and deliver the first load. The progress appears below the button. "
     "Home then shows every box in green.", "views/simulator.py", "Simulator"),
    ("Follow a customer", "Deliver load 2, then follow customer C002. Ben moved house, so Silver has two versions of "
     "him, while Bronze shows the row that caused it.", "views/follow.py", "Follow a record"),
    ("See a deletion", "Deliver load 3 and follow customer C004 and loyalty account 90004. The two sources show a "
     "deletion in different ways. Silver shows both the same way.", "views/follow.py", "Follow a record"),
    ("Meet a bad row", "Deliver load 4. Three rows are left out and the rest goes through. Open the item to see "
     "which rows and why.", "views/attention.py", "Needs attention"),
    ("Handle a held batch", "Deliver load 5. Two batches are held because reading them would do damage. "
     "Read what each item suggests.", "views/attention.py", "Needs attention"),
    ("See a business check fail", "Deliver loads 6 to 8. In load 8, Sales meets a category nobody has agreed. "
     "Trading waits for Sales, and Inventory carries on.", "views/home.py", "Home"),
    ("Draft your own model", "Choose a table and add what you need to know about its rows.", "views/draft_model.py",
     "Draft a model"),
    ("Start your own project", "Create a Gold project and build it.", "views/new_project.py", "New Gold project"),
]
for number, (heading, text, page, label) in enumerate(STEPS, start=1):
    words, link = st.columns([4, 1], vertical_alignment="center")
    words.markdown(f"**{number}. {heading}.** {text}")
    link.page_link(page, label=label, icon=":material/arrow_forward:")

st.subheader("Words used here")
st.markdown("""
| Word | Meaning |
|---|---|
| Unit | Related tables that one source system delivers together. |
| Batch | One numbered delivery from a unit. |
| Gate | The checks a batch must pass before Silver reads it. |
| Held | The batch failed a check. A person decides, or the source sends it again. |
| Entity | A thing the business talks about, such as a customer, put together from one or more source tables. |
| Published | Promised to other projects, with a fixed set of described columns. |
| Sandbox | A separate database where you can build a change without anyone else seeing it. |
""")
