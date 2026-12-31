"""Generate a complete Gold project. Pure: choices in, file contents out.

The result is an ordinary dbt project that builds straight away with one working model.
"""

import re
from dataclasses import dataclass

import yaml

from .interface import Interface, PublishedColumn, PublishedModel, compare, to_sources_yml
from .model import CROSS_DOMAIN, GOLD, Project
from .model_draft import tables_read

PROJECT_NAME = re.compile(r"gold_[a-z][a-z0-9_]{1,30}")
MODEL_NAME = re.compile(r"[a-z][a-z0-9_]{2,60}")


@dataclass(frozen=True)
class WrittenModel:
    """A published model as the two files that dbt reads."""
    name: str
    sql: str
    yml: str

    @property
    def files(self) -> dict[str, str]:
        return {f"models/published/{self.name}.sql": self.sql, f"models/published/{self.name}.yml": self.yml}

    @property
    def published(self) -> PublishedModel:
        """What readers will see, read back from the file."""
        entry = yaml.safe_load(self.yml)["models"][0]
        meta = entry["config"]["meta"]
        return PublishedModel(self.name, entry["description"], meta["grain"], tuple(meta["key"]), tuple(
            PublishedColumn(c["name"], c["data_type"], c["description"]) for c in entry["columns"]))


@dataclass(frozen=True)
class NewProject:
    project: Project
    interfaces: tuple[Interface, ...]  # of the projects it reads
    first_model: WrittenModel


def write_model(model: PublishedModel, sql: str, is_summary: bool) -> WrittenModel:
    # A column that rows are grouped by may be empty, and that is a group like any other.
    return WrittenModel(model.name, f"-- {_one_line(model.description)}\n{sql}", model_yml(model, not is_summary))


def layer_for(sql: str) -> str:
    """What a model reads decides the kind of project it belongs in."""
    return GOLD if {project for project, _ in tables_read(sql)} <= {"silver"} else CROSS_DOMAIN


def problems_with(new: NewProject, existing: tuple[Project, ...]) -> tuple[str, ...]:
    """Reasons this project cannot be created. Empty means it is ready."""
    project = new.project
    silver_only = set(project.reads_from) <= {"silver"}
    checks = (
        (not PROJECT_NAME.fullmatch(project.project),
         "The project name must start with gold_ and use only lower-case letters, digits and underscores."),
        (project.project in {p.project for p in existing}, f"{project.project} already exists."),
        (not project.title.strip() or not project.owner.strip() or not project.purpose.strip(),
         "Fill in the project's title, owner and purpose."),
        (not project.reads_from, "Choose at least one project to read from."),
        (project.layer == GOLD and not silver_only, "A domain project reads only Silver."),
        (project.layer == CROSS_DOMAIN and silver_only, "A cross-domain project reads at least one Gold project."),
    )
    return tuple(message for failed, message in checks if failed) + problems_with_model(new.first_model, project)


def problems_with_model(written: WrittenModel, project: Project, current: PublishedModel | None = None,
                        readers: tuple[str, ...] = ()) -> tuple[str, ...]:
    """Reasons this model cannot be saved in this project. current is the table it would replace."""
    foreign = sorted({name for name, _ in tables_read(written.sql)} - set(project.reads_from))
    checks = (
        (not MODEL_NAME.fullmatch(written.name),
         "The table name must use only lower-case letters, digits and underscores."),
        (not written.published.description.strip(), "Say what the table is for."),
        (any(mark in written.published.description for mark in ("{{", "{%", "{#")), "Leave dbt code out of the text."),
        (project.layer not in (GOLD, CROSS_DOMAIN), "Silver changes go through a pull request."),
        (bool(foreign), f"{project.project} does not read {', '.join(foreign)}."),
        (bool(current and readers and _breaks(current, written.published)),
         f"{', '.join(readers)} would lose columns they may use. Keep all columns, or choose another name."),
    )
    return tuple(message for failed, message in checks if failed)


def projects_that_can_hold(sql: str, projects: tuple[Project, ...]) -> tuple[Project, ...]:
    """Gold projects that already read everything this model needs."""
    needed = {name for name, _ in tables_read(sql)}
    return tuple(p for p in projects if p.layer in (GOLD, CROSS_DOMAIN) and p.is_enabled
                 and needed <= set(p.reads_from))


def generate_project(new: NewProject, shared_macros: dict[str, str]) -> dict[str, str]:
    """Map of path to content for the whole project."""
    return {
        "README.md": _readme(new),
        "framework.yml": _framework_yml(new.project),
        "dbt_project.yml": dbt_project_yml(new.project.project),
        "profiles.yml": profiles_yml(new.project.project),
        **new.first_model.files,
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


def model_yml(model: PublishedModel, key_is_filled: bool = True) -> str:
    """The contract of a published model: its key, its checks and every column described."""
    key = f"[{', '.join(model.key)}]"
    columns = "".join(_column_yml(c, key_is_filled and c.name in model.key) for c in model.columns)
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


def _column_yml(column: PublishedColumn, is_required: bool) -> str:
    tests = "        data_tests: [not_null]\n" if is_required else ""
    return (f"      - name: {column.name}\n        data_type: {column.data_type}\n"
            f"        description: {_quoted(column.description)}\n{tests}")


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

1. Open `models/published/{new.first_model.name}.sql` and change the query.
2. Describe any new column in the `.yml` file next to it. The build stops if the two disagree.
3. Build it in the sandbox: `dbt build --target demo_sandbox`. Look in `DEMO_SANDBOX`.
4. Open a pull request.
"""


def _breaks(old: PublishedModel, new: PublishedModel) -> bool:
    return any(change.is_breaking for change in compare(Interface("", "", (old,)), Interface("", "", (new,))))


def _one_line(text: str) -> str:
    return " ".join(text.split())


def _quoted(text: str) -> str:
    return '"' + _one_line(text).replace("\\", "\\\\").replace('"', '\\"') + '"'
