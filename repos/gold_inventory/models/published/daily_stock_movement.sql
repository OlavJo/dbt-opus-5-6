-- Units in and out of the warehouse, by day and item.
select
    movement.moved_at::date as movement_date,
    xref_product.sku,
    sum(iff(movement.stock_change > 0, movement.stock_change, 0)) as units_in,
    sum(iff(movement.stock_change < 0, -movement.stock_change, 0)) as units_out,
    sum(movement.stock_change) as net_change
from {{ ref('int_signed_movements') }} as movement
inner join {{ source('silver', 'xref_product') }} as xref_product
    on xref_product.item_code = movement.item_code
group by movement.moved_at::date, xref_product.sku
