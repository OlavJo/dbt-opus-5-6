-- Order lines that count as sales, with the product as it was when the order was placed.
-- Business rule: cancelled and returned orders are not sales.
select
    order_line.order_id,
    order_line.line_no,
    sales_order.customer_id,
    order_line.sku,
    sales_order.ordered_at,
    product.category as category_when_sold,
    order_line.quantity,
    order_line.unit_price,
    order_line.quantity * order_line.unit_price as net_sales
from {{ source('silver', 'order_line') }} as order_line
inner join {{ source('silver', 'sales_order') }} as sales_order
    on sales_order.order_id = order_line.order_id
left join {{ source('silver', 'product_history') }} as product
    on product.sku = order_line.sku
    and {{ as_at('product', 'sales_order.ordered_at') }}
where sales_order.order_status not in ('CANCELLED', 'RETURNED')
    and not order_line.is_deleted
    and not sales_order.is_deleted
