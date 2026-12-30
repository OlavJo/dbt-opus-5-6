# Change Silver safely

Every Gold project depends on Silver, so a change there needs more care than one in Gold.

1. **See who is affected.** In the **Catalogue**, open the table and choose **Used by**.
2. **Make the change,** then run `python -m dbt_framework.cli sync` from `platform/`. This copies the
   new interface into every Gold project. The difference in the pull request is what Gold will see.
3. **Set the version** in `repos/silver/framework.yml`:
   - Something added: raise the second number, for example 1.0 to 1.1.
   - Something removed, renamed or given another type: raise the first number. The check refuses a
     breaking change without it.
4. **For a breaking change,** go in two steps. Publish the new column beside the old one, let the Gold
   owners move over, and remove the old one later.
5. **Run the regression test** with `python -m dbt_framework.cli regression`.
6. **If published values are meant to change,** accept them with `--accept` and explain the difference
   in the pull request.

## When history has to be rebuilt

History is built from Bronze, batch by batch, so it can be rebuilt as long as Bronze still has every
batch. Drop the snapshot table in `HISTORY`, delete the unit's rows from `OPS.PROCESSED_BATCH`, and run
the pipeline. Try it in the CI environment first.
