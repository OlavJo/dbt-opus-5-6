"""Tell an environment which projects, sources and published models exist."""

from snowflake.snowpark import Session

from ..core.interface import Interface
from ..core.model import Project, SourceUnit
from ..core.registry import project_from, reads_from, source_units_from
from .database import Environment, execute, insert, replace_rows
from .projects import CompiledProject


def register_compiled(session: Session, env: Environment, compiled: CompiledProject) -> None:
    """Register a project from its own files. Silver brings its source units along."""
    register_project(session, env, project_from(compiled.settings), compiled.interface,
                     reads_from(compiled.manifest))
    if compiled.settings["layer"] == "silver":
        units = source_units_from(compiled.manifest)
        # The manifest was compiled for the default environment.
        _register_units(session, env, units)


def register_project(session: Session, env: Environment, project: Project, interface: Interface,
                     reads: tuple[tuple[str, str, str], ...]) -> None:
    replace_rows(session, f"{env.registry}.project", project.project, [{
        "project": project.project, "layer": project.layer, "title": project.title, "owner": project.owner,
        "purpose": project.purpose, "reads_from": ",".join(project.reads_from),
        "interface_version": interface.version, "is_enabled": project.is_enabled,
    }])
    execute(session, f"update {env.registry}.project set deployed_at = current_timestamp()::timestamp_ntz "
                     "where project = ?", project.project)
    replace_rows(session, f"{env.registry}.published_model", project.project, [
        {"project": project.project, "model": m.name, "description": m.description, "grain": m.grain,
         "key_columns": ",".join(m.key)} for m in interface.models])
    replace_rows(session, f"{env.registry}.published_column", project.project, [
        {"project": project.project, "model": m.name, "position": position, "column_name": c.name,
         "data_type": c.data_type, "description": c.description}
        for m in interface.models for position, c in enumerate(m.columns, start=1)])
    replace_rows(session, f"{env.registry}.model_read", project.project, [
        {"project": project.project, "model": model, "reads_project": source, "reads_model": table}
        for model, source, table in reads if source in project.reads_from])


def _register_units(session: Session, env: Environment, units: tuple[SourceUnit, ...]) -> None:
    execute(session, f"delete from {env.registry}.source_unit")
    execute(session, f"delete from {env.registry}.source_table")
    insert(session, f"{env.registry}.source_unit", [
        {"unit": u.unit, "title": u.title, "owner": u.owner,
         "database_name": env.database(u.database.split("_", 1)[1]), "schema_name": u.schema,
         "expected_every_hours": u.expected_every_hours} for u in units])
    insert(session, f"{env.registry}.source_table", [
        {"unit": t.unit, "table_name": t.table, "load_pattern": t.load_pattern, "key_columns": ",".join(t.key),
         "columns": ",".join(t.columns)} for u in units for t in u.tables])
