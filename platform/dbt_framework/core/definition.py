"""How each model is made, for people who want to look behind a table. Pure: a compiled project in, values out."""

from dataclasses import dataclass

from .gold_scaffold import WrittenModel
from .model_draft import tables_read


@dataclass(frozen=True)
class ModelDefinition:
    model: str
    kind: str                    # table, view, incremental or snapshot
    has_contract: bool
    sql_path: str
    sql_text: str
    yml_path: str
    yml_text: str
    built_from: tuple[str, ...]  # models of the same project, or project.model for a source


def definitions_from(manifest: dict, files: dict[str, str]) -> tuple[ModelDefinition, ...]:
    """Every model and snapshot of a compiled project. files holds the text of its yml files by path."""
    return tuple(_definition(node, files) for node in sorted(manifest["nodes"].values(), key=lambda n: n["name"])
                 if node["resource_type"] in ("model", "snapshot"))


def definition_of(written: WrittenModel) -> ModelDefinition:
    """A model written on the form, which no one has compiled yet."""
    sql_path, yml_path = written.files
    return ModelDefinition(written.name, "table", True, sql_path, written.sql, yml_path, written.yml,
                           tuple(".".join(table) for table in tables_read(written.sql)))


def steps_to(model: str, definitions: tuple[ModelDefinition, ...]) -> tuple[ModelDefinition, ...]:
    """The model itself, followed by everything in the same project that it is built from, nearest first."""
    by_name = {d.model: d for d in definitions}
    found: dict[str, ModelDefinition] = {}
    waiting = [model]
    while waiting:
        name = waiting.pop(0)
        if name in by_name and name not in found:
            found[name] = by_name[name]
            waiting += by_name[name].built_from
    return tuple(found.values())


def _definition(node: dict, files: dict[str, str]) -> ModelDefinition:
    yml_path = (node.get("patch_path") or "").split("://")[-1]
    path = node["original_file_path"]
    # A snapshot is declared in yml only.
    yml_path = path if path.endswith(".yml") else yml_path
    return ModelDefinition(
        model=node["name"],
        kind=node["config"]["materialized"],
        has_contract=bool((node["config"].get("contract") or {}).get("enforced")),
        sql_path="" if path.endswith(".yml") else path,
        sql_text="" if path.endswith(".yml") else node["raw_code"],
        yml_path=yml_path,
        yml_text=files.get(yml_path, ""),
        built_from=tuple(sorted(_parent_name(parent) for parent in node["depends_on"]["nodes"])),
    )


def _parent_name(unique_id: str) -> str:
    kind, _, *names = unique_id.split(".")
    return ".".join(names) if kind == "source" else names[0]
