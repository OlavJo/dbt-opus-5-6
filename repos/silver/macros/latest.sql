{# Reducing staged rows to one current row per key. Rejected rows never win. #}

{# Change records: the last change for each key. Keeps deletions, flagged by is_deleted. #}
{% macro latest_change(relation, key) -%}
    select *
    from {{ relation }}
    where rejection_reason is null
    qualify row_number() over (
        partition by {{ key | join(', ') }}
        order by source_seq desc, batch_seq desc, row_no desc
    ) = 1
{%- endmacro %}


{# Full copies: keys in the newest copy. A key missing from it was deleted at the source.
   A key whose newest row was rejected keeps its last good version, so a typing error
   is never mistaken for a deletion. #}
{% macro latest_copy(relation, key) -%}
    select staged.*
    from {{ relation }} as staged
    inner join (
        select distinct {{ key | join(', ') }}
        from {{ relation }}
        where batch_seq = (select max(batch_seq) from {{ relation }})
    ) as newest_copy
        on {% for column in key %}staged.{{ column }} = newest_copy.{{ column }}{% if not loop.last %} and {% endif %}{% endfor %}
    where staged.rejection_reason is null
    qualify row_number() over (
        partition by staged.{{ key | join(', staged.') }}
        order by staged.batch_seq desc, staged.row_no desc
    ) = 1
{%- endmacro %}
