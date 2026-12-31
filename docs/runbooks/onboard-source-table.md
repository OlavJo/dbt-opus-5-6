# Add a source table to Silver

For data engineers. Example: the `supplier` table that the warehouse system already lands.

1. Open **New source table**. Choose the unit and the table. Check the suggested types, mark the key,
   and describe each column. Download the files and unpack them over `repos/silver`.
2. Make the two small edits shown on the page: one in the unit's source file, one in
   `models/quality/rejected_rows.sql`.
3. Read the generated files. Change what the pattern does not cover:
   - Text that needs tidying, such as lower-case email addresses, belongs in the staging model.
   - Related tables from the same unit come together in the entity. `shop_customer.sql` is an example.
   - The entity ends with `stored_by()`, which adds the audit columns. If it joins tables, pass on the
     highest batch number, as `shop_customer.sql` does.
   - Business rules do not belong in Silver. If two analysts could disagree about it, leave it to Gold.
4. Bring the interface up to date and check the rules, from `platform/`:

   ```bash
   python -m dbt_framework.cli sync
   python -m dbt_framework.cli check
   ```

5. Add the table to the simulated loads and say what you expect:
   see [Extend the simulation](extend-simulation.md).
6. Raise the second number of `interface_version` in `repos/silver/framework.yml` and open a pull request.

## A whole new source system

Do the same for each table. In addition, write `models/staging/<unit>/_<unit>_sources.yml` by copying
an existing one, and make sure the loading team provides a control table: see
[what the framework expects from a loader](../hld.md#what-the-framework-expects-from-a-loader).
