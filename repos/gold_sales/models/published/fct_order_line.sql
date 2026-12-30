-- One row per product sold on an order.
select
    sold.order_id,
    sold.line_no,
    sold.customer_id,
    sold.sku,
    sold.ordered_at::date as order_date,
    product.category_group,
    sold.category_when_sold,
    sold.quantity,
    sold.unit_price,
    sold.net_sales
from {{ ref('int_sold_lines') }} as sold
left join {{ ref('dim_product') }} as product
    on product.sku = sold.sku
