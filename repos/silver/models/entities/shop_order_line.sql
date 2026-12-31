-- order_line as the source system describes it now: one row per key.
with order_line as (
    {{ latest_change(ref('stg_shop__order_line'), key=['order_id', 'line_no']) }}
)

select
    order_id,
    line_no,
    sku,
    quantity,
    unit_price,
    effective_at,
    {{ stored_by() }},
    {{ row_hash(['sku', 'quantity', 'unit_price']) }} as row_hash
from order_line
where not is_deleted
