-- product as the source system describes it now: one row per key.
with product as (
    {{ latest_change(ref('stg_shop__product'), key=['sku']) }}
)

select
    sku,
    product_name,
    category,
    unit_price,
    effective_at,
    {{ stored_by() }},
    {{ row_hash(['product_name', 'category', 'unit_price']) }} as row_hash
from product
where not is_deleted
