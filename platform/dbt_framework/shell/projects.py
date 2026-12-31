"""Project folders on disk: compile them, check them, and keep their framework/ folder up to date."""

import json
import os
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import yaml

from ..core.boundaries import boundary_problems
from ..core.gold_scaffold import profiles_yml
from ..core.interface import Interface, from_sources_yml, interface_of, to_sources_yml, version_problem
from ..resources import read_all
from .dbt_runner import run_dbt

REPOS_FOLDER = Path(__file__).parents[3] / "repos"


@dataclass(frozen=True)
class CompiledProject:
    folder: Path
    settings: dict
    manifest: dict

    @property
    def name(self) -> str:
        return self.settings["project"]

    @property
    def interface(self) -> Interface:
        return interface_of(self.manifest, self.settings["interface_version"])


def yml_files(folder: Path) -> dict[str, str]:
    """The text of every yml file that describes models or snapshots, by path."""
    return {path.relative_to(folder).as_posix(): path.read_text(encoding="utf-8")
            for part in ("models", "snapshots") for path in sorted((folder / part).rglob("*.yml"))}


def project_folders() -> tuple[Path, ...]:
    """Silver first, then Gold, then cross-domain."""
    order = {"silver": 0, "gold": 1, "cross_domain": 2}
    return tuple(sorted((path.parent for path in REPOS_FOLDER.glob("*/framework.yml")),
                        key=lambda folder: (order[_settings(folder)["layer"]], folder.name)))


def compile_project(folder: Path) -> CompiledProject:
    """Let dbt parse the project. No connection is made."""
    with tempfile.TemporaryDirectory() as target:
        outcome = run_dbt(folder, folder, "parse", "--target-path", target)
        if not outcome.succeeded:
            raise RuntimeError(f"{folder.name} does not parse:\n{outcome.message}")
        manifest = json.loads((Path(target) / "manifest.json").read_text(encoding="utf-8"))
    return CompiledProject(folder, _settings(folder), manifest)


def generated_files(settings: dict, interfaces: dict[str, Interface]) -> dict[str, str]:
    """What a project's framework/ folder and profiles.yml should contain."""
    macros = {f"framework/macros/{name}": text for name, text in read_all("shared_macros").items()}
    sources = {f"framework/models/{name}_sources.yml": to_sources_yml(interfaces[name])
               for name in settings["reads_from"]}
    return macros | sources | {"profiles.yml": profiles_yml(settings["project"])}


def sync(check_only: bool = False) -> tuple[str, ...]:
    """Bring every project's generated files up to date. Returns the files that were out of date."""
    interfaces: dict[str, Interface] = {}
    changed: tuple[str, ...] = ()
    for folder in project_folders():
        settings = _settings(folder)
        for path, content in generated_files(settings, interfaces).items():
            file = folder / path
            if not file.exists() or file.read_text(encoding="utf-8") != content:
                changed += (str(file.relative_to(REPOS_FOLDER)),)
                if not check_only:
                    file.parent.mkdir(parents=True, exist_ok=True)
                    file.write_text(content, encoding="utf-8")
        interfaces[folder.name] = compile_project(folder).interface
    return changed


def layer_problems(projects: Iterable[CompiledProject]) -> tuple[str, ...]:
    return tuple(f"{p.name}: {problem}" for p in projects for problem in boundary_problems(p.manifest, p.settings))


def release_problems(projects: Iterable[CompiledProject], released_repos: Path) -> tuple[str, ...]:
    """Compare each interface with the one in an earlier checkout, usually the main branch."""
    problems: tuple[str, ...] = ()
    for project in projects:
        copies = sorted(released_repos.glob(f"*/framework/models/{project.name}_sources.yml"))
        if copies:
            released = from_sources_yml(copies[0].read_text(encoding="utf-8"))
            problems += tuple(filter(None, [version_problem(released, project.interface)]))
    return problems


def _settings(folder: Path) -> dict:
    return yaml.safe_load((folder / "framework.yml").read_text(encoding="utf-8"))


def project_files(folder: Path) -> dict[str, bytes]:
    """The files to deploy: everything in the project except what dbt and git leave behind."""
    left_out = {"target", "logs", "dbt_packages", ".git"}
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in sorted(folder.rglob("*"))
        if path.is_file() and not left_out & set(path.relative_to(folder).parts) and os.path.getsize(path) > 0
    }
