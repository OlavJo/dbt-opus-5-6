"""Put the framework and the dbt projects into Snowflake. Every step can be repeated."""

import io
import zipfile
from pathlib import Path

from snowflake.snowpark import Session

from ..core.model import Project
from ..core.registry import project_from
from ..resources import read_all
from ..simulation.units import LANDING_PLACES
from .database import Environment, execute, query, run_script
from .projects import CompiledProject, compile_project, project_files, project_folders
from .registration import register_compiled

PACKAGE_FOLDER = Path(__file__).parents[1]
UI_FOLDER = PACKAGE_FOLDER.parent / "ui"
RUNBOOKS_FOLDER = PACKAGE_FOLDER.parents[1] / "docs" / "runbooks"
DBT_VERSION = "1.12.3"


def deploy_everything(session: Session, env: Environment, with_ui: bool = True) -> None:
    deploy_platform(session, env)
    for folder in project_folders():
        deploy_project(session, env, compile_project(folder))
    deploy_worker(session, env)
    if with_ui:
        deploy_ui(session, env)


def deploy_platform(session: Session, env: Environment) -> None:
    """Databases, control tables, stages, and the landing databases of the simulated sources."""
    scripts = read_all("sql")
    run_script(session, scripts["platform.sql"], env=env.name)
    run_script(session, scripts["control_tables.sql"], env=env.name)
    execute(session, f"create stage if not exists {env.app}.code")
    execute(session, f"create stage if not exists {env.app}.project_files")
    for place in LANDING_PLACES:
        execute(session, f"create database if not exists {env.database(place.database)}")
        execute(session, f"create schema if not exists {env.database(place.database)}.{place.schema} "
                         "with managed access")


def deploy_project(session: Session, env: Environment, compiled: CompiledProject) -> None:
    """Create or update one dbt project from its folder, with its database, role and registration."""
    project = project_from(compiled.settings)
    create_project_home(session, env, project)
    publish_files(session, env, project.project, project_files(compiled.folder))
    register_compiled(session, env, compiled)


def create_project_home(session: Session, env: Environment, project: Project) -> None:
    """The project's database and role, able to read exactly what framework.yml lists."""
    owner_role = query(session, "select current_role() as role")[0]["role"]
    scripts = read_all("sql")
    run_script(session, scripts["project.sql"], env=env.name, project=project.project.upper(), owner_role=owner_role)
    published = [(env.database(name), "PUBLISHED") for name in project.reads_from]
    landing = [(env.database(p.database), p.schema) for p in LANDING_PLACES] if project.layer == "silver" else []
    for database, schema in published + landing:
        run_script(session, scripts["read_access.sql"], database=database, schema=schema,
                   reader=f"{env.name}_{project.project.upper()}_BUILD")


def publish_files(session: Session, env: Environment, project: str, files: dict[str, bytes]) -> None:
    """Copy a project's files to a stage and make them the live version of its dbt project object."""
    folder = f"@{env.app}.project_files/{project}"
    execute(session, f"remove {folder}/")
    for path, content in files.items():
        _put(session, content, f"{folder}/{path}")
    exists = query(session, f"show dbt projects like '{project}' in schema {env.app}")
    if exists:
        execute(session, f"alter dbt project {env.app}.{project} deploy from '{folder}'")
    else:
        execute(session, f"create dbt project {env.app}.{project} from '{folder}' dbt_version = '{DBT_VERSION}' "
                         f"default_target = '{env.target}' auto_compile = false")


def add_files(session: Session, env: Environment, project: str, files: dict[str, bytes]) -> None:
    """Add files to a live dbt project, or replace them. The other files stay."""
    folder = f"@{env.app}.project_files/{project}"
    for path, content in files.items():
        _put(session, content, f"{folder}/{path}")
    execute(session, f"alter dbt project {env.app}.{project} deploy from '{folder}'")


def deploy_worker(session: Session, env: Environment) -> None:
    _put(session, package_zip(), f"@{env.app}.code/dbt_framework.zip")
    run_script(session, read_all("sql")["worker.sql"], env=env.name)


def deploy_ui(session: Session, env: Environment) -> None:
    """The Streamlit app, with a copy of the framework package it calls and the runbooks it shows."""
    folder = f"@{env.app}.code/ui"
    execute(session, f"remove {folder}/")
    files = (_folder_files(UI_FOLDER, "") | _folder_files(PACKAGE_FOLDER, "dbt_framework/")
             | _folder_files(RUNBOOKS_FOLDER, "runbooks/"))
    for path, content in files.items():
        _put(session, content, f"{folder}/{path}")
    execute(session, f"create or replace streamlit {env.app}.framework from '{folder}' "
                     f"main_file = 'streamlit_app.py' query_warehouse = {env.name}_WH title = 'dbt framework'")
    execute(session, f"alter streamlit {env.app}.framework add live version from last")


def package_zip() -> bytes:
    """The framework package as the zip file that the worker procedure imports."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, content in _folder_files(PACKAGE_FOLDER, "dbt_framework/").items():
            archive.writestr(path, content)
    return buffer.getvalue()


def _folder_files(folder: Path, prefix: str) -> dict[str, bytes]:
    return {
        prefix + path.relative_to(folder).as_posix(): path.read_bytes()
        for path in sorted(folder.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts and path.stat().st_size > 0
    }


def _put(session: Session, content: bytes, location: str) -> None:
    session.file.put_stream(io.BytesIO(content), location, auto_compress=False, overwrite=True)
