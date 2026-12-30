{# Write one row per dbt node to the control database at the end of a framework run.
   Runs started by hand carry no step_id and are not recorded. #}

{% macro record_results(results) %}
    {% if execute and var('step_id', none) and results | length > 0 %}
        {% set insert_rows %}
            insert into {{ environment() }}_CONTROL.OPS.NODE_RESULT (
                step_id, project, node_name, resource_type, attached_to, status, failures,
                message, explanation, failing_rows_sql, execution_seconds, recorded_at
            )
            {% for result in results %}
            {% set node = result.node %}
            {% set needs_attention = result.status | string in ['error', 'fail', 'warn'] %}
            select
                {{ sql_text(var('step_id')) }},
                {{ sql_text(project_name) }},
                {{ sql_text(node.name) }},
                {{ sql_text(node.resource_type | string) }},
                {{ sql_text((node.attached_node or '').split('.') | last) }},
                {{ sql_text(result.status | string) }},
                {{ result.failures or 0 }},
                {{ sql_text((result.message or '')[:2000]) }},
                {{ sql_text(node.config.get('meta', {}).get('explanation', '')) }},
                {{ sql_text(node.compiled_code if needs_attention and node.resource_type == 'test' else '') }},
                {{ result.execution_time | round(3) }},
                current_timestamp()::timestamp_ntz
            {% if not loop.last %}union all{% endif %}
            {% endfor %}
        {% endset %}
        {% do run_query(insert_rows) %}
    {% endif %}
{% endmacro %}

{% macro sql_text(value) -%}
    '{{ (value or '') | replace('\\', '\\\\') | replace("'", "''") }}'
{%- endmacro %}
