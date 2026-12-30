# A unit is late

No batch has arrived within the expected time plus six hours. Everything built from this unit is out
of date, but not wrong. Nothing has failed inside Snowflake.

1. Ask the owner, named on the item, whether the delivery failed.
2. Tell the people who rely on it. **Catalogue** shows which projects read each table.
3. When the batch arrives, the next run picks it up. Several late batches are read one by one, so
   history is complete.

If the unit is meant to deliver less often, change `expected_every_hours` in its source file in the
Silver project, for example `models/staging/crm/_crm_sources.yml`.
