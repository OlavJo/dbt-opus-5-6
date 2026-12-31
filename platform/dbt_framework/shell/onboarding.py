"""Create a Gold project or a table from the UI: files, database, role, dbt project object and registration."""

import io
import zipfile

from snowflake.snowpark import Session
from snowflake.snowpark.types import (
    BooleanType,
    DataType,
    DateType,
    DecimalType,
    DoubleType,
    LongType,
    StringType,
    TimestampTimeZone,
    TimestampType,
    TimeType,
)

from ..core.definition import ModelDefinition, definition_of
from ..core.gold_scaffold import NewProject, WrittenModel, generate_project, problems_with, problems_with_model
from ..core.interface import Interface, PublishedColumn, PublishedModel
from ..core.model import Project
from ..core.model_draft import tables_read
from ..resources import read_all
from .database import Environment, query
from .deploy import add_files, create_project_home, publish_files
from .registration import register_model, register_project
from .state import read_projects


def read_interfaces(session: Session, env: Environment) -> tuple[Interface, ...]:
    """Every project's published interface, as registered in this environment."""
    versions = query(session, f"select project, interface_version from {env.registry}.project order by project")
    models = query(session, f"select * from {env.registry}.published_model order by project, model")
    columns = query(session, f"select * from {env.registry}.published_column order by project, model, position")
    return tuple(
        Interface(v["project"], v["interface_version"], tuple(
            PublishedModel(m["model"], m["description"], m["grain"], tuple(m["key_columns"].split(",")), tuple(
                PublishedColumn(c["column_name"], c["data_type"], c["description"])
                for c in columns if (c["project"], c["model"]) == (m["project"], m["model"])))
            for m in models if m["project"] == v["project"]))
        for v in versions)


def read_definitions(session: Session, env: Environment, project: str) -> tuple[ModelDefinition, ...]:
    rows = query(session, f"select * from {env.registry}.model_definition where project = ? order by model", project)
    return tuple(ModelDefinition(
        r["model"], r["kind"], r["has_contract"], r["sql_path"], r["sql_text"], r["yml_path"], r["yml_text"],
        tuple(name for name in (r["built_from"] or "").split(",") if name)) for r in rows)


def project_file_set(new: NewProject) -> dict[str, str]:
    return generate_project(new, read_all("shared_macros"))


def as_zip(files: dict[str, str], folder: str) -> bytes:
    """A zip to unpack into a new repository."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, content in files.items():
            archive.writestr(f"{folder}/{path}", content)
    return buffer.getvalue()


def to_request(new: NewProject) -> dict[str, str]:
    """The answers on the form, as the arguments of a request to the worker."""
    p = new.project
    return {"project": p.project, "layer": p.layer, "title": p.title, "owner": p.owner, "purpose": p.purpose,
            "reads_from": ",".join(p.reads_from)} | model_request(new.first_model)


def model_request(written: WrittenModel) -> dict[str, str]:
    return {"model": written.name, "sql": written.sql, "yml": written.yml}


def from_request(arguments: dict[str, str], interfaces: tuple[Interface, ...]) -> NewProject:
    reads_from = tuple(arguments["reads_from"].split(","))
    project = Project(arguments["project"], arguments["layer"], arguments["title"], arguments["owner"],
                      arguments["purpose"], reads_from)
    return NewProject(project, tuple(i for i in interfaces if i.project in reads_from), _model_in(arguments))


def create_project(session: Session, env: Environment, arguments: dict[str, str]) -> None:
    """After this the project is live: every pipeline run builds it."""
    new = from_request(arguments, read_interfaces(session, env))
    # Checked again here, because the name becomes part of statements that run with the owner's rights.
    _stop_on(problems_with(new, read_projects(session, env)))
    create_project_home(session, env, new.project)
    publish_files(session, env, new.project.project, _as_bytes(project_file_set(new)))
    written = new.first_model
    register_project(session, env, new.project, Interface(new.project.project, "1.0", (written.published,)),
                     _reads_of(written), (definition_of(written),))


def save_model(session: Session, env: Environment, arguments: dict[str, str]) -> None:
    """Add a table to a live project, or replace one."""
    written = _model_in(arguments)
    projects = {p.project: p for p in read_projects(session, env)}
    if arguments["project"] not in projects:
        raise ValueError(f"There is no project {arguments['project']}.")
    project = projects[arguments["project"]]
    current = current_model(read_interfaces(session, env), project.project, written.name)
    readers = readers_of(session, env, project.project, written.name)
    _stop_on(problems_with_model(written, project, current, readers))
    add_files(session, env, project.project, _as_bytes(written.files))
    register_model(session, env, project, written.published, _reads_of(written), definition_of(written))


def current_model(interfaces: tuple[Interface, ...], project: str, model: str) -> PublishedModel | None:
    return next((m for i in interfaces if i.project == project for m in i.models if m.name == model), None)


def readers_of(session: Session, env: Environment, project: str, model: str) -> tuple[str, ...]:
    rows = query(session, f"select distinct project from {env.registry}.model_read "
                          "where reads_project = ? and reads_model = ? order by project", project, model)
    return tuple(r["project"] for r in rows)


def column_types(session: Session, sql: str) -> dict[str, str]:
    """The type of each column of a query, as Snowflake sees it. The query is compiled, not run."""
    return {field.name.strip('"').lower(): _type_name(field.datatype) for field in session.sql(sql).schema.fields}


def _type_name(data_type: DataType) -> str:
    if isinstance(data_type, DecimalType):
        return f"number({data_type.precision},{data_type.scale})"
    if isinstance(data_type, TimestampType):
        return "timestamp_tz" if data_type.tz == TimestampTimeZone.TZ else \
            "timestamp_ltz" if data_type.tz == TimestampTimeZone.LTZ else "timestamp_ntz"
    simple = {StringType: "varchar", LongType: "number(38,0)", DoubleType: "float", BooleanType: "boolean",
              DateType: "date", TimeType: "time"}
    return next((name for kind, name in simple.items() if isinstance(data_type, kind)), "variant")


def _model_in(arguments: dict[str, str]) -> WrittenModel:
    return WrittenModel(arguments["model"], arguments["sql"], arguments["yml"])


def _reads_of(written: WrittenModel) -> tuple[tuple[str, str, str], ...]:
    return tuple((written.name, project, table) for project, table in tables_read(written.sql))


def _as_bytes(files: dict[str, str]) -> dict[str, bytes]:
    return {path: content.encode() for path, content in files.items()}


def _stop_on(problems: tuple[str, ...]) -> None:
    if problems:
        raise ValueError(" ".join(problems))
