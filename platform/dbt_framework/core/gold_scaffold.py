"""Generate a complete Gold project. Pure: choices in, file contents out.

The result is an ordinary dbt project that builds straight away with one working model, so an
analyst starts by changing something that works.
"""

import re
from dataclasses import dataclass

import yaml

from .interface import Interface, PublishedColumn, PublishedModel, to_sources_yml
from .model import Project

LAYERS = {"gold": "One business domain. Reads Silver only.",
          "cross_domain": "Combines domains. Reads other Gold projects, and Silver if needed."}
# Columns that manage history rather than describe the business.
HOUSEKEEPING = ("is_deleted", "changed_at", "batch_seq", "version_no", "valid_from", "valid_to", "is_current")


@dataclass(frozen=True)
class NewProject:
    project: Project
    interfaces: tuple[Interface, ...]  # of the projects it reads
    starts_from: str                   # project.model that the first model is based on
    first_model: str


def problems_with(new: NewProject, existing: tuple[Project, ...]) -> tuple[str, ...]:
    """Reasons this project cannot be created. Empty means it is ready."""
    project = new.project
    silver_only = set(project.reads_from) <= {"silver"}
    checks = (
        (not re.fullmatch(r"gold_[a-z][a-z0-9_]{1,30}", project.project),
         "The name must start with gold_ and use only lower-case letters, digits and underscores."),
        (project.project in {p.project for p in existing}, f"{project.project} already exists."),
        (not project.title.strip() or not project.owner.strip() or not project.purpose.strip(),
         "Fill in the title, the owner and the purpose."),
        (not project.reads_from, "Choose at least one project to read from."),
        (project.layer == "gold" and not silver_only, "A domain project reads only Silver."),
        (project.layer == "cross_domain" and silver_only, "A cross-domain project reads at least one Gold project."),
        (not re.fullmatch(r"[a-z][a-z0-9_]{2,60}", new.first_model),
         "The first model's name must use only lower-case letters, digits and underscores."),
    )
    return tuple(message for failed, message in checks if failed)


def first_model(new: NewProject) -> PublishedModel:
    """The published model a new project starts with: a tidy copy of one table it reads."""
    source = _find(new.interfaces, new.starts_from)
    columns = tuple(c for c in source.columns if c.name not in HOUSEKEEPING)
    return PublishedModel(new.first_model, f"Starts as a copy of {new.starts_from}. Change it to suit.",
                          source.grain, source.key, columns)


def generate_project(new: NewProject, shared_macros: dict[str, str]) -> dict[str, str]:
    """Map of path to content for the whole project."""
    model = first_model(new)
    source_project, source_model = new.starts_from.split(".")
    has_deletions = any(c.name == "is_deleted" for c in _find(new.interfaces, new.starts_from).columns)
    return {
        "README.md": _readme(new),
        "framework.yml": _framework_yml(new.project),
        "dbt_project.yml": dbt_project_yml(new.project.project),
        "profiles.yml": profiles_yml(new.project.project),
        f"models/published/{model.name}.sql": _model_sql(model, source_project, source_model, has_deletions),
        f"models/published/{model.name}.yml": model_yml(model),
        **{f"framework/macros/{name}": text for name, text in shared_macros.items()},
        **{f"framework/models/{i.project}_sources.yml": to_sources_yml(i) for i in new.interfaces},
    }


def dbt_project_yml(project: str) -> str:
    return f"""name: {project}
version: "1.0.0"
config-version: 2
require-dbt-version: ">=1.12.0,<1.13.0"
profile: {project}

# framework/ is written by the framework: what you may read, as sources, and shared macros.
macro-paths: [macros, framework/macros]
model-paths: [models, framework/models]
seed-paths: [seeds]
test-paths: [tests]

vars:
  step_id: null

on-run-end:
  - "{{{{ record_results(results) }}}}"

models:
  {project}:
    intermediate:
      +schema: work
      +materialized: view
    published:
      +schema: published
      +materialized: table
      +contract: {{enforced: true}}
      +access: public

seeds:
  {project}:
    +schema: work
"""


def profiles_yml(project: str) -> str:
    """Snowflake supplies the account and user itself, so the file holds no secrets."""
    def output(environment: str, database: str, schema: str) -> dict:
        return {"type": "snowflake", "account": "set by Snowflake", "user": "set by Snowflake",
                "role": f"{environment}_{project}_BUILD".upper(), "warehouse": f"{environment}_WH",
                "database": database, "schema": schema, "threads": 4}

    name = project.upper()
    content = {project: {"target": "demo", "outputs": {
        "demo": output("DEMO", f"DEMO_{name}", "WORK"),
        "demo_sandbox": output("DEMO", "DEMO_SANDBOX", name),
        "ci": output("CI", f"CI_{name}", "WORK"),
    }}}
    return ("# Generated by the framework. demo is the running environment, demo_sandbox is for trying a change,\n"
            "# and ci is the regression test.\n" + yaml.safe_dump(content, sort_keys=False))


def model_yml(model: PublishedModel) -> str:
    """The contract of a published model: its key, its checks and every column described."""
    key = f"[{', '.join(model.key)}]"
    columns = "".join(_column_yml(c, c.name in model.key) for c in model.columns)
    return f"""version: 2

models:
  - name: {model.name}
    description: {_quoted(model.description)}
    config:
      meta: {{key: {key}, grain: {_quoted(model.grain)}}}
    data_tests:
      - unique_key: {{arguments: {{key: {key}}}}}
    columns:
{columns}"""


def _column_yml(column: PublishedColumn, is_key: bool) -> str:
    tests = "        data_tests: [not_null]\n" if is_key else ""
    return (f"      - name: {column.name}\n        data_type: {column.data_type}\n"
            f"        description: {_quoted(column.description)}\n{tests}")


def _model_sql(model: PublishedModel, source_project: str, source_model: str, has_deletions: bool) -> str:
    columns = ",\n    ".join(c.name for c in model.columns)
    only_active = "\nwhere not is_deleted" if has_deletions else ""
    return f"""-- Your first model. Say here, in one sentence, what one row means to the business.
select
    {columns}
from {{{{ source('{source_project}', '{source_model}') }}}}{only_active}
"""


def _framework_yml(project: Project) -> str:
    content = {"project": project.project, "layer": project.layer, "title": project.title, "owner": project.owner,
               "purpose": project.purpose, "reads_from": list(project.reads_from), "interface_version": "1.0"}
    return ("# Who this project is, for the framework. Read when the project is deployed.\n"
            + yaml.safe_dump(content, sort_keys=False, allow_unicode=True))


def _readme(new: NewProject) -> str:
    project = new.project
    return f"""# {project.title}

{project.purpose}

- **Owner:** {project.owner}
- **Reads from:** {', '.join(project.reads_from)}

## Where things go

| Folder | What belongs there |
|---|---|
| `models/published/` | Tables other people use. Each one needs a description, a key and a contract. |
| `models/intermediate/` | Steps on the way. Checks here stop bad data before a published table changes. |
| `seeds/` | Small lists the business agrees on, as CSV files. |
| `framework/` | Written by the framework. Read it, but do not edit it. Its models list every table you may use. |

## First change

1. Open `models/published/{new.first_model}.sql` and change the query.
2. Describe any new column in the `.yml` file next to it. The build stops if the two disagree.
3. Build it in the sandbox: `dbt build --target demo_sandbox`. Look in `DEMO_SANDBOX`.
4. Open a pull request.
"""


def _find(interfaces: tuple[Interface, ...], name: str) -> PublishedModel:
    project, model = name.split(".")
    return next(m for i in interfaces if i.project == project for m in i.models if m.name == model)


def _quoted(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'
