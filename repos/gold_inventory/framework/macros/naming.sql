{# Where models are built. The profile target decides the environment:

     demo          DEMO_<PROJECT>.<layer schema>            the running environment
     demo_sandbox  DEMO_SANDBOX.<PROJECT>_<layer schema>    a safe place to try a change
     ci            CI_<PROJECT>.<layer schema>              the regression test #}

{% macro environment() -%}
    {{ target.name.split('_') | first | upper }}
{%- endmacro %}

{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- set layer = (custom_schema_name or 'work') | trim | upper -%}
    {%- if target.name.endswith('_sandbox') -%}
        {{ target.schema }}_{{ layer }}
    {%- else -%}
        {{ layer }}
    {%- endif -%}
{%- endmacro %}
