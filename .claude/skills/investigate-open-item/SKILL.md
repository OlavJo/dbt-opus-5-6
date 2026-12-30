---
name: investigate-open-item
description: Investigate an item from the Needs attention page, such as a held batch, rejected rows or a failed project, and propose a fix.
---

# Investigate an open item

1. The key says what kind of item it is. Read its runbook in `docs/runbooks/`:

   | Key starts with | Runbook |
   |---|---|
   | `batch_held/` | `batch-held.md` |
   | `rejected_rows/` | `rows-rejected.md` |
   | `project_failed/`, `project_blocked/`, `check_warned/` | `project-failed.md` |
   | `unit_late/` | `unit-late.md` |
   | `new_column/` | `new-column.md` |
   | `run_unfinished/` | `pipeline-stopped.md` |

2. Find the rows that prove the cause. Use only `select`. Bronze has the evidence, because it is never
   changed. For a blocked project, investigate the project it waits for.
3. If the same thing can be shown with a simulated load, reproduce it offline with
   `python -m dbt_framework.cli demo`.
4. Report the cause, the rows that show it, who has to act, and your recommendation.
5. If the fix is in this repository, open a pull request with the regression test passing.

Do not accept, skip or acknowledge the item, and do not change Bronze. Recommend, and let a person decide.
