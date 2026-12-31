-- stock_item as the source system describes it now: one row per key.
with stock_item as (
    {{ latest_copy(ref('stg_wms__stock_item'), key=['item_code']) }}
)

select
    item_code,
    item_description,
    bin_location,
    reorder_level,
    effective_at,
    {{ stored_by() }},
    {{ row_hash(['item_description', 'bin_location', 'reorder_level']) }} as row_hash
from stock_item
where not is_deleted
