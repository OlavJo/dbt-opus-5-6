-- sales_order as the source system describes it now: one row per key.
with sales_order as (
    {{ latest_change(ref('stg_shop__sales_order'), key=['order_id']) }}
)

select
    order_id,
    customer_id,
    order_status,
    ordered_at,
    effective_at,
    {{ stored_by() }},
    {{ row_hash(['customer_id', 'order_status', 'ordered_at']) }} as row_hash
from sales_order
where not is_deleted
