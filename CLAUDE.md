# Working on this repository

A dbt framework on Snowflake with a Streamlit app. Read `docs/hld.md` before changing how it works, and
`docs/decisions.md` before undoing something that looks odd.

## Rules that must hold

- Only open source dbt 1.12.3. No dbt Labs account features and no dbt packages.
- Silver holds no business logic. Only `xref_` models may join Silver tables. If two analysts could
  disagree about a rule, it belongs in Gold.
- A Gold project reads only what `reads_from` in its `framework.yml` lists.
- Files under `repos/*/framework/` and every `profiles.yml` are generated. Change the source in
  `platform/`, then run `sync`.
- `platform/dbt_framework/core/` and `simulation/` stay pure: no Snowflake, files or clock.
- Work out expected results in the load files by hand. Never copy them from a run.
- Accepting, skipping or acknowledging an item is a person's decision. Do not do it for them.
- Never write credentials to a file.

## Commands, from `platform/`

| Command | When |
|---|---|
| `python -m pytest` | After changing Python. Takes seconds. |
| `python -m pytest -m ui` | After changing the app. |
| `python -m dbt_framework.cli sync` | After changing a published model or a shared macro. |
| `python -m dbt_framework.cli check` | After changing any dbt project. |
| `python -m dbt_framework.cli regression` | Once, before a pull request. Takes about five minutes. |
| `ruff check .` | Before a commit. |

## Style

The code is read by careful engineers in a risk-averse organisation. Prefer small pure functions, plain
names and explicit column lists. Comment on why, not what. Text in the app says what happened, what it
means and what to do, in words an analyst uses.
