# Add a Gold model

For analysts. You write the business logic. The framework takes care of history, checks and access.

1. **Find your data.** Search the **Catalogue**. Everything there is clean, typed and safe to join on
   its key. **Follow a record** shows what the values really look like.
2. **Draft it.** Open **Draft a model** and choose the table whose rows you want to keep. Add related
   tables, preview the result and copy the SQL.
3. **Save it** in your project as `models/published/<name>.sql`. Put steps on the way in
   `models/intermediate/`.
4. **Describe it** in `models/published/<name>.yml`: one sentence, the key, and every column. Copy the
   file of another model and change it.
5. **Add a check** for each assumption that would make the result wrong if it broke. Put it on an
   intermediate model, so that bad data stops before a published table changes. Give it an
   `explanation` that tells a colleague what to do. `every_category_has_a_group` in Sales is an example.
6. **Try it** in the sandbox: `dbt build --target demo_sandbox --select +<name>`.
7. **Open a pull request.** The checks tell you if something is missing.

## Things to know

- Deleted records stay in Silver with `is_deleted = true`. Decide what a deletion means for your question.
- Use a `_history` table with `as_at()` for a value as it was at a moment, such as a price on the order date.
- Cancelled orders, returns and similar rules are yours to define. Silver passes them on untouched.
