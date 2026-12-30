{# Versions of a key follow each other with no gap and no overlap, and end with one current version. #}
{% test continuous_history(model, key) %}
with versions as (
    select
        {{ key | join(', ') }},
        version_no,
        valid_from,
        valid_to,
        lead(valid_from) over (partition by {{ key | join(', ') }} order by version_no) as next_valid_from
    from {{ model }}
)

select *
from versions
where valid_to is distinct from next_valid_from
    or valid_to < valid_from
{% endtest %}
