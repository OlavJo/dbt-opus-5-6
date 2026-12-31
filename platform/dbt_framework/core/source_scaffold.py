"""Generate the Silver files for one Bronze table. Pure: specification in, file contents out.

Every Silver entity follows the same four steps, so a new table starts as generated files
that an engineer then edits. Nothing here is hidden at run time: the output is ordinary dbt.
"""

from dataclasses import dataclass

LOAD_PATTERNS = ("change_records", "full_copy", "append_only")


@dataclass(frozen=True)
class ColumnSpec:
    name: str
    data_type: str
    description: str
    is_key: bool = False
    # Only for legacy text dates, such as 'DD/MM/YYYY'.
    date_format: str | None = None


@dataclass(frozen=True)
class TableSpec:
    unit: str
    table: str
    entity: str
    load_pattern: str
    description: str
    columns: tuple[ColumnSpec, ...]

    @property
    def key(self) -> tuple[str, ...]:
        return tuple(column.name for column in self.columns if column.is_key)

    @property
    def keeps_history(self) -> bool:
        return self.load_pattern != "append_only"


def problems_with(spec: TableSpec) -> tuple[str, ...]:
    """Reasons this specification cannot be generated. Empty means it is ready."""
    names = [column.name for column in spec.columns]
    checks = (
        (not spec.key, "Choose at least one key column."),
        (len(names) != len(set(names)), "Two columns have the same name."),
        (spec.load_pattern not in LOAD_PATTERNS, f"Load pattern must be one of {', '.join(LOAD_PATTERNS)}."),
        (not spec.entity.isidentifier(), "Entity name must be a plain identifier, such as sales_order."),
    )
    return tuple(message for failed, message in checks if failed)


def generate_source_files(spec: TableSpec) -> dict[str, str]:
    """Map of repository path to file content for one Bronze table."""
    always = {
        f"models/staging/{spec.unit}/stg_{spec.unit}__{spec.table}.sql": _staging_sql(spec),
        f"models/published/{spec.entity}.sql": _current_sql(spec) if spec.keeps_history else _events_sql(spec),
        f"models/published/{spec.entity}.yml": _published_yml(spec),
    }
    with_history = {
        f"models/entities/{spec.unit}_{spec.entity}.sql": _entity_sql(spec),
        f"snapshots/{spec.unit}_{spec.entity}_snapshot.yml": _snapshot_yml(spec),
        f"models/published/{spec.entity}_history.sql": _history_sql(spec),
    }
    return always | (with_history if spec.keeps_history else {})


def generate_source_yml(unit: str, title: str, owner: str, database: str, schema: str,
                        expected_every_hours: int, specs: tuple[TableSpec, ...]) -> str:
    """The dbt source file for a unit. It is also the unit's registration with the framework."""
    tables = "\n".join(source_table_yml(spec) for spec in specs)
    return f"""version: 2

# This file registers the unit with the framework: deploying Silver reads the meta blocks below.
sources:
  - name: {unit}
    description: {title}
    database: "{{{{ target.name.split('_') | first | upper }}}}_{database}"
    schema: {schema}
    config:
      meta:
        owner: {owner}
        expected_every_hours: {expected_every_hours}
    tables:
{tables}
"""


def source_table_yml(spec: TableSpec) -> str:
    columns = ", ".join(column.name for column in spec.columns)
    return f"""      - name: {spec.table}
        description: {spec.description}
        config:
          meta:
            load_pattern: {spec.load_pattern}
            key: [{', '.join(spec.key)}]
            columns: [{columns}]"""


def _typed(column: ColumnSpec) -> str:
    type_name = f"date {column.date_format}" if column.date_format else column.data_type
    return f"{{{{ typed('{column.name}', '{type_name}') }}}} as {column.name}"


def _staging_sql(spec: TableSpec) -> str:
    columns = ",\n    ".join(_typed(column) for column in spec.columns)
    required = ", ".join(f"'{name}'" for name in spec.key)
    parsed = ", ".join(
        f"'{c.name}': '{f'date {c.date_format}' if c.date_format else c.data_type}'"
        for c in spec.columns if not c.data_type.startswith("varchar")
    )
    return f"""-- Every accepted row landed for {spec.unit}.{spec.table}: typed, checked, nothing removed.
select
    {columns},
    {{{{ audit_columns('{spec.load_pattern}') }}}},
    {{{{ rejection_reason(required=[{required}], parsed={{{parsed}}}) }}}} as rejection_reason
from {{{{ accepted_rows('{spec.unit}', '{spec.table}') }}}}
"""


def _entity_sql(spec: TableSpec) -> str:
    macro = "latest_change" if spec.load_pattern == "change_records" else "latest_copy"
    key = ", ".join(f"'{name}'" for name in spec.key)
    columns = ",\n    ".join(column.name for column in spec.columns)
    attributes = ", ".join(f"'{column.name}'" for column in spec.columns if not column.is_key)
    return f"""-- {spec.entity} as the source system describes it now: one row per key.
with {spec.table} as (
    {{{{ {macro}(ref('stg_{spec.unit}__{spec.table}'), key=[{key}]) }}}}
)

select
    {columns},
    effective_at,
    {{{{ stored_by() }}}},
    {{{{ row_hash([{attributes}]) }}}} as row_hash
from {spec.table}
where not is_deleted
"""


def _snapshot_yml(spec: TableSpec) -> str:
    return f"""version: 2

snapshots:
  - name: {spec.unit}_{spec.entity}_snapshot
    relation: ref('{spec.unit}_{spec.entity}')
    description: SCD2 history of {spec.entity}, one row per version. Read it through {spec.entity}_history.
    config:
      unique_key: [{', '.join(spec.key)}]
      meta: {{unit: {spec.unit}}}
"""


def _column_lines(spec: TableSpec) -> str:
    return "".join(f"    {column.name},\n" for column in spec.columns)


def _current_sql(spec: TableSpec) -> str:
    return f"""-- Latest known version of every {spec.entity}. Deleted keys stay, flagged by is_deleted.
select
{_column_lines(spec)}    dbt_valid_from as changed_at,
    dbt_is_deleted = 'True' as is_deleted,
    batch_seq,
    step_id,
    loaded_at
from {{{{ ref('{spec.unit}_{spec.entity}_snapshot') }}}}
where dbt_valid_to is null
"""


def _history_sql(spec: TableSpec) -> str:
    key = ", ".join(spec.key)
    return f"""-- Every version of every {spec.entity}. Join with as_at() to see it as it was at a point in time.
select
    dbt_scd_id as {spec.entity}_version_id,
{_column_lines(spec)}    row_number() over (partition by {key} order by dbt_valid_from, dbt_updated_at) as version_no,
    dbt_valid_from as valid_from,
    dbt_valid_to as valid_to,
    dbt_valid_to is null as is_current,
    dbt_is_deleted = 'True' as is_deleted,
    batch_seq,
    step_id,
    loaded_at
from {{{{ ref('{spec.unit}_{spec.entity}_snapshot') }}}}
"""


def _events_sql(spec: TableSpec) -> str:
    key = ", ".join(f"'{name}'" for name in spec.key)
    return f"""-- Every {spec.entity} once, however many times the source delivered it.
{{{{ config(materialized='incremental', unique_key=[{key}], on_schema_change='append_new_columns') }}}}

with new_rows as (
    select *
    from {{{{ ref('stg_{spec.unit}__{spec.table}') }}}}
    where rejection_reason is null
    {{% if is_incremental() %}}
        and batch_seq > (select coalesce(max(batch_seq), 0) from {{{{ this }}}})
    {{% endif %}}
)

select
{_column_lines(spec)}    {{{{ stored_by() }}}}
from new_rows
qualify row_number() over (partition by {', '.join(spec.key)} order by batch_seq desc, row_no desc) = 1
"""


def _column_yml(name: str, data_type: str, description: str, tests: str = "") -> str:
    return f"""      - name: {name}
        data_type: {data_type}
        description: {description}
{tests}"""


def _audit_yml(batch: str) -> list[str]:
    return [
        _column_yml("batch_seq", "number(38,0)", batch),
        _column_yml("step_id", "varchar", "Framework run that stored it. Look it up under Runs."),
        _column_yml("loaded_at", "timestamp_ntz", "When Silver stored it."),
    ]


def _published_yml(spec: TableSpec) -> str:
    business = [
        _column_yml(c.name, c.data_type, c.description,
                    "        data_tests: [not_null]\n" if c.is_key else "")
        for c in spec.columns
    ]
    key = f"[{', '.join(spec.key)}]"
    if not spec.keeps_history:
        return "version: 2\n\nmodels:\n" + _model_yml(
            spec.entity, spec.description, key, "One row per event.", f"unique_key: {{arguments: {{key: {key}}}}}",
            business + _audit_yml("Bronze batch that delivered the row."))
    current = _model_yml(
        spec.entity, spec.description, key, "One row per key: its latest version, including deleted keys.",
        f"unique_key: {{arguments: {{key: {key}}}}}",
        business + [
            _column_yml("changed_at", "timestamp_ntz", "When this version took effect in the source."),
            _column_yml("is_deleted", "boolean", "True when the source no longer has this record."),
        ] + _audit_yml("Bronze batch that brought this version."))
    history = _model_yml(
        f"{spec.entity}_history", f"{spec.description} Every version over time.", key, "One row per version.",
        f"continuous_history: {{arguments: {{key: {key}}}}}",
        [_column_yml(f"{spec.entity}_version_id", "varchar", "Identifies this version.",
                     "        data_tests: [unique]\n")]
        + business + [
            _column_yml("version_no", "number(38,0)", "1 for the first version Silver saw."),
            _column_yml("valid_from", "timestamp_ntz", "When this version took effect in the source."),
            _column_yml("valid_to", "timestamp_ntz", "When it was replaced. Empty for the current version."),
            _column_yml("is_current", "boolean", "True for the latest version."),
            _column_yml("is_deleted", "boolean", "True when this version records a deletion."),
        ] + _audit_yml("Bronze batch that brought this version."))
    return "version: 2\n\nmodels:\n" + current + "\n" + history


def _model_yml(name: str, description: str, key: str, grain: str, test: str, columns: list[str]) -> str:
    return f"""  - name: {name}
    description: {description}
    config:
      meta: {{key: {key}, grain: "{grain}"}}
    data_tests:
      - {test}
    columns:
""" + "".join(columns)
