# A source has a new column

Silver reads only the columns it knows, so nothing changed. The item is there so that a useful column
is not missed.

- **If nobody needs it,** acknowledge the item.
- **If it is useful,** add it to Silver:
  1. Add the column to `columns` for the table in `models/staging/<unit>/_<unit>_sources.yml`. This
     closes the item.
  2. Add it to the staging model, the entity (including the list in `row_hash`), and the published
     models with their `.yml` file.
  3. Follow [Change Silver safely](change-silver.md) from step 2.

Adding a column to `row_hash` gives every record a new version in the next run, because each one now
has a value it did not have before.
