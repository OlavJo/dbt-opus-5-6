-- Net sales by day and reporting group.
select
    order_date,
    category_group,
    count(distinct order_id) as orders,
    sum(quantity) as units_sold,
    sum(net_sales) as net_sales
from {{ ref('fct_order_line') }}
group by order_date, category_group
