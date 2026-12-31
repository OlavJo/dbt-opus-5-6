-- Latest known version of every sales_order. Deleted keys stay, flagged by is_deleted.
select
    order_id,
    customer_id,
    order_status,
    ordered_at,
    dbt_valid_from as changed_at,
    dbt_is_deleted = 'True' as is_deleted,
    batch_seq,
    step_id,
    loaded_at
from {{ ref('shop_sales_order_snapshot') }}
where dbt_valid_to is null
