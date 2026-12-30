"""Write the first draft of a Gold model: a main table with the related tables joined correctly.

Keys and history are where new analysts go wrong, and the published interface already knows both.
"""

from .gold_scaffold import HOUSEKEEPING
from .interface import Interface, PublishedModel


def related_models(interfaces: tuple[Interface, ...], main: str) -> tuple[str, ...]:
    """Models that can be joined to the main one without multiplying its rows."""
    main_columns = {c.name for c in _model(interfaces, main).columns}
    return tuple(
        f"{interface.project}.{model.name}"
        for interface in interfaces for model in interface.models
        if f"{interface.project}.{model.name}" != main and model.key and set(model.key) <= main_columns
    )


def moments_in(interfaces: tuple[Interface, ...], main: str) -> tuple[str, ...]:
    """Columns of the main model that can say 'as it was at this moment'."""
    return tuple(c.name for c in _model(interfaces, main).columns
                 if c.data_type.startswith(("timestamp", "date")) and c.name not in ("valid_to",))


def draft_query(interfaces: tuple[Interface, ...], main: str, related: tuple[str, ...], moment: str = "") -> str:
    """SQL ready to paste into a model file."""
    main_model = _model(interfaces, main)
    aliases = {name: _alias(name) for name in (main, *related)}
    taken = {c.name for c in main_model.columns}
    columns = [f"{aliases[main]}.{c.name}" for c in main_model.columns if c.name not in HOUSEKEEPING]
    for name in related:
        new = [c.name for c in _model(interfaces, name).columns
               if c.name not in taken and c.name not in HOUSEKEEPING and not c.name.endswith("_version_id")]
        taken |= set(new)
        columns += [f"{aliases[name]}.{column}" for column in new]
    joins = "".join(_join(_model(interfaces, name), name, aliases[name], aliases[main], moment) for name in related)
    only_active = f"\nwhere not {aliases[main]}.is_deleted" if _has(main_model, "is_deleted") else ""
    return ("select\n    " + ",\n    ".join(columns)
            + f"\nfrom {_source(main)} as {aliases[main]}{joins}{only_active}\n")


def _join(model: PublishedModel, name: str, alias: str, main_alias: str, moment: str) -> str:
    on_key = "\n    and ".join(f"{alias}.{k} = {main_alias}.{k}" for k in model.key)
    if not _has(model, "version_no"):
        version = ""
    elif moment:
        version = f"\n    and {{{{ as_at('{alias}', '{main_alias}.{moment}') }}}}"
    else:
        version = f"\n    and {alias}.is_current"
    return f"\nleft join {_source(name)} as {alias}\n    on {on_key}{version}"


def _source(name: str) -> str:
    project, model = name.split(".")
    return f"{{{{ source('{project}', '{model}') }}}}"


def _alias(name: str) -> str:
    return name.split(".")[1]


def _has(model: PublishedModel, column: str) -> bool:
    return any(c.name == column for c in model.columns)


def _model(interfaces: tuple[Interface, ...], name: str) -> PublishedModel:
    project, model = name.split(".")
    return next(m for i in interfaces if i.project == project for m in i.models if m.name == model)
