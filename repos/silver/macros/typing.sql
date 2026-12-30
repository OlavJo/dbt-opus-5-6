{# Bronze business columns arrive as text. These macros convert them without ever failing the run:
   a value that does not convert becomes null, and rejection_reason() says why. #}

{% macro typed(column, data_type) -%}
    {%- set text = "nullif(trim(" ~ column ~ "), '')" -%}
    {%- if data_type.startswith('varchar') -%}
        {{ text }}
    {%- elif data_type.startswith('date ') -%}
        try_to_date({{ text }}, '{{ data_type[5:] }}')
    {%- else -%}
        try_cast({{ text }} as {{ data_type }})
    {%- endif -%}
{%- endmacro %}


{# First problem found with a landed row, in words. Null means the row is accepted.
     required: columns that must have a value
     parsed:   column: type pairs whose text must convert #}
{% macro rejection_reason(required, parsed={}) -%}
    case
        {%- for column in required %}
        when {{ typed(column, 'varchar') }} is null then '{{ column }} is missing'
        {%- endfor %}
        {%- for column, data_type in parsed.items() %}
        when {{ typed(column, 'varchar') }} is not null and {{ typed(column, data_type) }} is null
            then '{{ column }} is not a valid {{ data_type }}: ' || {{ column }}
        {%- endfor %}
    end
{%- endmacro %}


{# One value that changes whenever any listed column changes. Drives SCD2 change detection. #}
{% macro row_hash(columns) -%}
    md5(concat_ws('|'
        {%- for column in columns %}, coalesce({{ column }}::varchar, '<null>'){% endfor -%}
    ))
{%- endmacro %}
