{# Reading Bronze. Only batches the framework accepted, up to the batch this run is processing. #}

{% macro accepted_rows(unit, table) -%}
    {%- set ceiling = var('batch_ceiling', {}).get(unit) -%}
    {%- set skipped = var('skipped_batches', {}).get(unit, []) -%}
    (
        select *
        from {{ source(unit, table) }}
        where true
        {%- if ceiling is not none %}
            and _batch_seq <= {{ ceiling }}
        {%- endif %}
        {%- if skipped %}
            and _batch_seq not in ({{ skipped | join(', ') }})
        {%- endif %}
    )
{%- endmacro %}


{# The same five columns whatever the load pattern, so later steps need not know the pattern. #}
{% macro audit_columns(load_pattern) -%}
    {%- if load_pattern == 'change_records' -%}
    _op = 'D' as is_deleted,
    _source_seq as source_seq,
    _changed_at as effective_at,
    {%- else -%}
    false as is_deleted,
    _batch_seq as source_seq,
    _extracted_at as effective_at,
    {%- endif %}
    _batch_seq as batch_seq,
    _row_no as row_no
{%- endmacro %}
