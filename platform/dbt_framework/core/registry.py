"""Read what a compiled dbt project says about itself. Pure: manifest and framework.yml in, values out."""

from .model import Project, SourceTable, SourceUnit


def project_from(settings: dict) -> Project:
    return Project(
        project=settings["project"], layer=settings["layer"], title=settings["title"], owner=settings["owner"],
        purpose=settings["purpose"], reads_from=tuple(settings["reads_from"]),
    )


def source_units_from(manifest: dict) -> tuple[SourceUnit, ...]:
    """The Bronze units Silver reads, from the meta blocks of its source files."""
    sources = sorted(manifest["sources"].values(), key=lambda s: (s["source_name"], s["name"]))
    names = tuple(dict.fromkeys(s["source_name"] for s in sources))
    return tuple(_unit([s for s in sources if s["source_name"] == name]) for name in names)


def reads_from(manifest: dict) -> tuple[tuple[str, str, str], ...]:
    """(reading model, project read, model read) for every read across a project boundary."""
    return tuple(sorted(
        (node["name"], parent.split(".")[2], parent.split(".")[3])
        for node in manifest["nodes"].values() if node["resource_type"] == "model"
        for parent in node["depends_on"]["nodes"] if parent.startswith("source.")
    ))


def _unit(sources: list[dict]) -> SourceUnit:
    first = sources[0]
    return SourceUnit(
        unit=first["source_name"],
        title=first["source_description"],
        owner=first["source_meta"]["owner"],
        database=first["database"],
        schema=first["schema"],
        expected_every_hours=first["source_meta"]["expected_every_hours"],
        tables=tuple(SourceTable(
            unit=s["source_name"], table=s["name"], load_pattern=s["meta"]["load_pattern"],
            key=tuple(s["meta"]["key"]), columns=tuple(s["meta"]["columns"]),
        ) for s in sources),
    )
