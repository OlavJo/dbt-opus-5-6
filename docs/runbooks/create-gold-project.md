# Start a Gold project

For analysts. Takes about ten minutes. You need a question, not dbt.

1. Open **Build a model** and choose the table that has one row for each thing you want to count or list.
   **Look it up** opens it in the **Catalogue**. Your choices are still there when you come back.
2. Add columns from related tables, remove the ones you do not need, and add calculations. Switch on
   **Summarise** to add rows together. The result below the choices changes as you go.
3. Name the table and say what it is for. Choose **A new Gold project** and fill in who owns it and why.
   A table that reads other Gold projects makes it a cross-domain project.
4. Choose **Create the project and build it**. After about a minute the page shows your table, how many rows
   it has and how many checks passed.
5. Choose **Download the dbt files** and put them in a new repository. In this prototype, that is a new
   folder under `repos/`. From now on, change the project there.
6. Continue with [Add a Gold model](add-gold-model.md).

If you change your mind, disable the project so the pipeline leaves it alone:

```sql
update DEMO_CONTROL.REGISTRY.PROJECT set is_enabled = false where project = 'gold_example';
```
