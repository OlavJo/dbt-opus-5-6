---
name: add-gold-model
description: Add or change a model in a Gold project, from the business question to a tested pull request.
---

# Add a Gold model

Follow `docs/runbooks/add-gold-model.md`. In addition:

1. Settle the grain first: what is one row? Say it in the first comment line of the model.
2. Look for the data in `framework/models/*_sources.yml` in the project. If it is not there, stop and say
   which source table is missing. Do not read Bronze or another project's work tables.
3. List the business rules you had to assume, such as what counts as a sale. Ask about the ones that change
   the result, and write each one as a comment beginning with "Business rule:".
4. Join `_history` tables with `as_at()`. Never write the date condition by hand.
5. Give every published model a key, a contract and described columns. Put checks on intermediate models,
   each with an `explanation` that says what to do.
6. Run `sync`, `check` and `regression` from `platform/`. Work out by hand what the new table should show
   after load 9, and compare. Then accept the new expected rows with `regression --accept`.
