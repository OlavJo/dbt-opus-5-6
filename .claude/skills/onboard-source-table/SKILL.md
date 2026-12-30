---
name: onboard-source-table
description: Bring a landed Bronze table, or a whole new source system, into the Silver project.
---

# Onboard a source table

Follow `docs/runbooks/onboard-source-table.md`. In addition:

1. Look at real rows before you choose types. Check the key: is it present and unique within a batch?
2. Generate the files with `generate_source_files` from `platform/dbt_framework/core/source_scaffold.py`,
   the code behind the app's **New source table** page. Then edit them.
3. Keep Silver free of business rules. Lower-casing an email address is shaping. Deciding which orders
   count as sales is not.
4. Ask the owner of the source what each column means. Do not guess descriptions: every Gold project
   will read them.
5. Add rows to the simulated loads, including at least one change and one deletion, and state the
   expected number of versions.
