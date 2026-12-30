{# dbt dates a deletion with the time the snapshot runs. We use the extract time of the batch
   being processed instead, so history does not depend on when the pipeline happened to run,
   and replaying the same batches gives the same history. dbt calls this macro by name. #}

{% macro snowflake__snapshot_get_time() -%}
    {%- set unit = (model.config.get('meta', {}) if model is defined else {}).get('unit') -%}
    {%- set as_of = var('as_of', {}).get(unit) -%}
    {%- if as_of -%}
        '{{ as_of }}'::timestamp_ntz
    {%- else -%}
        current_timestamp()::timestamp_ntz
    {%- endif -%}
{%- endmacro %}
