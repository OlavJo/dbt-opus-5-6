-- Units on the shelf for each item, and whether it is time to reorder.
with movement_totals as (
    select
        item_code,
        sum(stock_change) as units_on_hand,
        max(moved_at) as last_moved_at
    from {{ ref('int_signed_movements') }}
    group by item_code
)

select
    xref_product.sku,
    item.item_code,
    item.item_description,
    item.bin_location,
    coalesce(movement_totals.units_on_hand, 0) as units_on_hand,
    item.reorder_level,
    coalesce(movement_totals.units_on_hand, 0) < item.reorder_level as needs_reorder,
    movement_totals.last_moved_at
from {{ source('silver', 'stock_item') }} as item
inner join {{ source('silver', 'xref_product') }} as xref_product
    on xref_product.item_code = item.item_code
left join movement_totals
    on movement_totals.item_code = item.item_code
where not item.is_deleted
