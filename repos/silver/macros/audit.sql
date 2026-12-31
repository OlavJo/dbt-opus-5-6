{# Where a version came from: the Bronze batch, the framework run that stored it, and when. #}

{# For an entity: the last columns before row_hash. batch_seq says which column holds the batch. #}
{% macro stored_by(batch_seq='batch_seq') -%}
    {{ batch_seq }} as batch_seq,
    '{{ var('step_id') or 'by hand' }}' as step_id,
    current_timestamp()::timestamp_ntz as loaded_at
{%- endmacro %}


{# After a snapshot. dbt records a deletion by copying the previous version, audit columns included,
   so they are corrected here. A copy always carries an older batch than the one being processed. #}
{% macro stamp_deletions() -%}
    {%- set unit = model.config.get('meta', {}).get('unit') -%}
    {%- set ceiling = var('batch_ceiling', {}).get(unit) -%}
    {%- set as_of = var('as_of', {}).get(unit) -%}
    {%- if ceiling and as_of -%}
        update {{ this }}
        set
            batch_seq = {{ ceiling }},
            step_id = '{{ var('step_id') or 'by hand' }}',
            loaded_at = current_timestamp()::timestamp_ntz
        where dbt_is_deleted = 'True'
            and dbt_valid_to is null
            and dbt_valid_from = '{{ as_of }}'::timestamp_ntz
            and coalesce(batch_seq, 0) < {{ ceiling }}
    {%- endif -%}
{%- endmacro %}
