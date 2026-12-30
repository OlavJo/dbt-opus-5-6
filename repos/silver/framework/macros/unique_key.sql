{# No two rows share the same key. Works for keys of more than one column. #}
{% test unique_key(model, key) %}
select {{ key | join(', ') }}, count(*) as row_count
from {{ model }}
group by {{ key | join(', ') }}
having count(*) > 1
{% endtest %}
