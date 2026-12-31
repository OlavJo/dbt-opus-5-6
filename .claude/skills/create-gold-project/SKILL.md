---
name: create-gold-project
description: Start a new Gold data mart project, domain or cross-domain, with a working first model.
---

# Create a Gold project

The app does this on its **Build a model** page, as described in `docs/runbooks/create-gold-project.md`.
To do it in the repository instead:

1. Agree the name, title, owner, purpose, what it reads, and the first model's starting table.
2. Generate it with the same code the app uses, from `platform/`:

   ```python
   from dbt_framework.core.gold_scaffold import NewProject, generate_project, problems_with, write_model
   from dbt_framework.core.model import Project
   from dbt_framework.core.model_draft import Draft, columns_at_first, columns_offered, describe_draft, draft_query
   from dbt_framework.resources import read_all
   from dbt_framework.shell.projects import REPOS_FOLDER, compile_project

   reads_from = ("silver",)
   interfaces = tuple(compile_project(REPOS_FOLDER / name).interface for name in reads_from)
   main = "silver.customer"
   draft = Draft(main, columns=columns_at_first(columns_offered(interfaces, main, ())))
   model = describe_draft(interfaces, draft, "customer_overview", "What the table is for.", types={})
   new = NewProject(
       Project("gold_example", "gold", "Example", "Owning team", "Which question it answers.", reads_from),
       interfaces, write_model(model, draft_query(interfaces, draft), draft.is_summary))
   assert not problems_with(new, ())
   for path, content in generate_project(new, read_all("shared_macros")).items():
       file = REPOS_FOLDER / new.project.project / path
       file.parent.mkdir(parents=True, exist_ok=True)
       file.write_text(content, encoding="utf-8")
   ```

   A draft can also have related tables, calculations and a summary. `types` then holds the data type of
   each calculation.
3. Run `check` and `regression --accept`, then continue with the add-gold-model skill.
