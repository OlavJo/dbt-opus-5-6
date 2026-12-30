# A project failed, or is waiting for one that did

dbt stopped at the first problem on each branch of the project. Tables after that point were not
rebuilt, so readers still see the last good results. Projects that read this one wait.

## If a check failed

1. Read the explanation on the item, then choose **Show the rows**.
2. Decide where the problem is:
   - **The data is wrong.** Ask the owner of the source to correct it. The next run retries by itself.
   - **The business has something new,** such as a category that no reporting group covers. Agree what
     it means, then change the project. For Sales this is one line in `seeds/category_group.csv`.
   - **The rule is wrong.** Change the check, and say why in the pull request.
3. Do not remove a check to get a project through. If the rows are acceptable for now, set
   `severity: warn` on the check, so that people are still told.

## If a model could not be built

The item shows the message from Snowflake. Common causes:

| Message contains | Cause |
|---|---|
| does not exist or not authorized | The project reads something that `reads_from` in `framework.yml` does not list, or the source has not been built yet. |
| contract | The query and the `.yml` file next to it no longer describe the same columns. |
| Division by zero, or Numeric value | An unusual value in the data. Handle it in the model. |

Try the correction in the sandbox first: `dbt build --target demo_sandbox --select <model>+`.

## If dbt could not start

The project itself does not compile. Open **Runs** for the full message. This normally cannot reach a
running environment, because the pull request checks compile every project.

## Afterwards

Deploy the project, then choose **Run again**. Projects that were waiting run by themselves.
