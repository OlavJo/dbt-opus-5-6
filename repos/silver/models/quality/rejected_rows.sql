-- Every landed row that Silver could not accept, and whether the source has since sent a good one.
{% set staged_tables = [
    ('shop', 'customer', ['customer_id']),
    ('shop', 'customer_address', ['customer_id']),
    ('shop', 'product', ['sku']),
    ('shop', 'sales_order', ['order_id']),
    ('shop', 'order_line', ['order_id', 'line_no']),
    ('crm', 'account', ['account_no']),
    ('wms', 'stock_item', ['item_code']),
    ('wms', 'stock_movement', ['movement_id']),
] %}

{% for unit, table, key in staged_tables %}
{% set staged = ref('stg_' ~ unit ~ '__' ~ table) %}
select
    '{{ unit }}' as unit,
    '{{ table }}' as table_name,
    rejected.batch_seq,
    rejected.row_no,
    concat_ws(' / '{% for column in key %}, coalesce(rejected.{{ column }}::varchar, '(missing)'){% endfor %}) as row_key,
    rejected.rejection_reason,
    exists (
        select 1
        from {{ staged }} as later
        where later.rejection_reason is null
            and later.batch_seq > rejected.batch_seq
            {% for column in key %}and later.{{ column }} = rejected.{{ column }}
            {% endfor %}
    ) as is_corrected
from {{ staged }} as rejected
where rejected.rejection_reason is not null
{% if not loop.last %}union all{% endif %}
{% endfor %}
