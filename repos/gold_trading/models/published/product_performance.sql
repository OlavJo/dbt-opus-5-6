-- What each product has sold and what is left, with a suggestion for the buyer.
with sales as (
    select
        sku,
        sum(quantity) as units_sold,
        sum(net_sales) as net_sales
    from {{ source('gold_sales', 'fct_order_line') }}
    group by sku
)

select
    product.sku,
    product.product_name,
    product.category_group,
    coalesce(sales.units_sold, 0) as units_sold,
    coalesce(sales.net_sales, 0) as net_sales,
    stock.units_on_hand,
    case
        when stock.needs_reorder then 'REORDER'
        when coalesce(sales.units_sold, 0) = 0 then 'PROMOTE'
        else 'HOLD'
    end as suggestion
from {{ source('gold_sales', 'dim_product') }} as product
left join sales
    on sales.sku = product.sku
left join {{ source('gold_inventory', 'stock_on_hand') }} as stock
    on stock.sku = product.sku
where product.is_on_sale
