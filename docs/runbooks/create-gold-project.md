# Start a Gold project

For analysts. Takes about ten minutes.

1. Open **New Gold project**. Choose *Domain* if you need only Silver, or *Cross-domain* if you want
   to combine Gold projects.
2. Fill in the form. Start the first model from the Silver table that is closest to your question.
3. Choose **Create it in Snowflake**. The project is created and built, which takes about a minute. Your
   table then appears in the **Catalogue**.
4. Choose **Download the files** and put them in a new repository. In this prototype, that is a new
   folder under `repos/`. From now on, change the project there.
5. Continue with [Add a Gold model](add-gold-model.md).

If you change your mind, disable the project so the pipeline leaves it alone:

```sql
update DEMO_CONTROL.REGISTRY.PROJECT set is_enabled = false where project = 'gold_example';
```
