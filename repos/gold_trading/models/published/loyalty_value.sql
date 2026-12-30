-- Net sales by loyalty tier, to see whether the programme pays its way.
select
    coalesce(customer.loyalty_tier, 'NOT A MEMBER') as loyalty_tier,
    count(distinct customer.customer_id) as customers,
    count(distinct order_line.order_id) as orders,
    coalesce(sum(order_line.net_sales), 0) as net_sales
from {{ source('gold_sales', 'dim_customer') }} as customer
left join {{ source('gold_sales', 'fct_order_line') }} as order_line
    on order_line.customer_id = customer.customer_id
where customer.is_active
group by coalesce(customer.loyalty_tier, 'NOT A MEMBER')
