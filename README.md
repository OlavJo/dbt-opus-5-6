# A dbt framework on Snowflake, run from a Streamlit app

This framework turns copies of source systems into data that analysts can trust, using only open source
dbt 1.12.3 and Snowflake. People work with it through a Streamlit app in Snowflake: they watch loads,
deal with problems, look up data, and start new projects there.

It comes with a made-up company, Tussock Outdoor Co, whose three source systems deliver small daily loads.
The loads show every feature on data you can read on one screen. They are also the regression test.

![Home page after load 8: a check in Sales failed, so Trading waits and Inventory carries on](docs/images/home.png)

## Try it in five minutes, without Snowflake

```bash
python -m venv .venv && source .venv/bin/activate      # Python 3.11 or 3.12
pip install -r platform/requirements-dev.txt
cd platform
python -m dbt_framework.cli demo
```

This opens the app on your machine, on top of a local stand-in for Snowflake. Choose **Guided tour**.

## What is where

| Folder | What it stands for |
|---|---|
| `repos/silver` | The Silver repository. Owned by data engineering. |
| `repos/gold_sales`, `repos/gold_inventory` | One repository per domain data mart. Owned by analysts. |
| `repos/gold_trading` | A cross-domain mart that reads the other two. |
| `platform/` | The framework repository: the engine, the simulator and the app. |
| `docs/` | The design, the decisions behind it, and the runbooks. |
| `.claude/skills/` | The runbooks as skills for a coding agent. |

In a real organisation, each folder under `repos/` is a repository of its own. Each one is complete:
nothing in it refers to another folder.

## Read next

| You are | Start with |
|---|---|
| An analyst | The **Guided tour** in the app, then [Add a Gold model](docs/runbooks/add-gold-model.md) |
| On support | [The runbooks](docs/runbooks), which the app also shows beside each problem |
| A data engineer | [The design](docs/hld.md), then [Add a source table](docs/runbooks/onboard-source-table.md) |
| Reviewing the code | [A map of the code](docs/code-map.md) with diagrams, then [a reading order](docs/reading-order.md) |
| Setting it up | [Set up or deploy an environment](docs/runbooks/deploy.md) |
