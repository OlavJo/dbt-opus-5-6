# Silver

Owned by data engineering. Clean, typed data with full history, and no business rules.

1. `models/staging`: one model per Bronze table. Types, checks, and rows delivered twice. Rejected rows are marked.
2. `models/entities`: tables of one unit brought together. One current row per key.
3. `snapshots`: every version of every record.
4. `models/published`: what Gold may read, under a contract. `xref_` models match keys between units.
5. `models/quality`: the rows that were not accepted, with the reason.

Every pull request runs the regression test, because every Gold project depends on this one.
