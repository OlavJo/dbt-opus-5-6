"""The layering rules, checked against a compiled dbt project. Pure: manifest in, problems out.

Silver may shape data but not apply business logic, and only cross references may join across units.
Gold reads other projects only through their published interface.
"""

import re

from .interface import published_nodes

# "from database.schema" or "join schema.table" written by hand instead of ref() or source().
HARD_CODED_TABLE = re.compile(r"\b(?:from|join)\s+[\w\"]+\.[\w\"]+", re.IGNORECASE)
COMMENT = re.compile(r"--[^\n]*|\{#.*?#\}", re.DOTALL)


def boundary_problems(manifest: dict, project: dict) -> tuple[str, ...]:
    """Every broken rule, in words. Empty means the project keeps to its layer."""
    layer_rules = _silver_problems if project["layer"] == "silver" else _gold_problems
    return tuple(sorted((*layer_rules(manifest, project), *_common_problems(manifest))))


def _common_problems(manifest: dict) -> tuple[str, ...]:
    models = _nodes(manifest, "model")
    hard_coded = tuple(
        f"{node['name']}: use ref() or source() instead of the table name '{match.group(0).split()[-1]}'"
        for node in models if (match := HARD_CODED_TABLE.search(COMMENT.sub("", node["raw_code"])))
    )
    unpublishable = tuple(
        problem for node in published_nodes(manifest) for problem in (
            not node["config"]["contract"]["enforced"]
            and f"{node['name']}: a published model needs an enforced contract",
            not node["description"] and f"{node['name']}: a published model needs a description",
            not node["config"]["meta"].get("key") and f"{node['name']}: a published model needs meta.key",
            *(f"{node['name']}.{c['name']}: published columns need a description"
              for c in node["columns"].values() if not c["description"]),
        ) if problem
    )
    return hard_coded + unpublishable


def _gold_problems(manifest: dict, project: dict) -> tuple[str, ...]:
    allowed = set(project["reads_from"])
    direct = tuple(
        f"{node['name']}: reads {parent.split('.')[2]}, which framework.yml does not list under reads_from"
        for node in _nodes(manifest, "model", "snapshot") for parent in node["depends_on"]["nodes"]
        if parent.startswith("source.") and parent.split(".")[2] not in allowed
    )
    beyond_silver = tuple(
        f"framework.yml: a gold project may read only silver, not {name}. Use layer cross_domain for that"
        for name in sorted(allowed - {"silver"}) if project["layer"] == "gold"
    )
    return direct + beyond_silver


def _silver_problems(manifest: dict, project: dict) -> tuple[str, ...]:
    nodes = {n["unique_id"]: n for n in _nodes(manifest, "model", "snapshot")}
    problems = tuple(
        problem for node in nodes.values() for problem in _silver_node_problems(node, nodes)
    )
    reported = {parent for n in nodes.values() if n["name"] == "rejected_rows" for parent in n["depends_on"]["nodes"]}
    unreported = tuple(
        f"{node['name']}: add it to models/quality/rejected_rows.sql, or its bad rows go unnoticed"
        for unique_id, node in nodes.items() if _step(node) == "staging" and unique_id not in reported
    )
    return problems + unreported


def _silver_node_problems(node: dict, nodes: dict[str, dict]) -> tuple[str, ...]:
    step, name = _step(node), node["name"]
    parents = node["depends_on"]["nodes"]
    parent_steps = {_step(nodes[p]) if p in nodes else "source" for p in parents}
    units = {_unit(p, nodes) for p in parents}
    if step == "staging":
        return () if parent_steps == {"source"} and len(parents) == 1 else (
            f"{name}: a staging model reads exactly one Bronze table",)
    if step == "entities":
        return () if parent_steps == {"staging"} and len(units) == 1 else (
            f"{name}: an entity reads only the staging models of its own unit",)
    if step == "published" and name.startswith("xref_"):
        return () if parent_steps == {"published"} else (
            f"{name}: a cross reference reads only published Silver models",)
    if step == "published":
        return () if len(parents) == 1 and parent_steps <= {"snapshots", "staging"} else (
            f"{name}: only cross references (xref_) may join Silver tables",)
    return ()


def _step(node: dict) -> str:
    return "snapshots" if node["resource_type"] == "snapshot" else node["fqn"][1]


def _unit(unique_id: str, nodes: dict[str, dict]) -> str:
    """Staging models live in a folder named after their unit."""
    return nodes[unique_id]["fqn"][2] if unique_id in nodes and _step(nodes[unique_id]) == "staging" else ""


def _nodes(manifest: dict, *resource_types: str) -> tuple[dict, ...]:
    return tuple(n for n in manifest["nodes"].values() if n["resource_type"] in resource_types)
