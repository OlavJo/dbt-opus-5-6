-- Latest known version of every order_line. Deleted keys stay, flagged by is_deleted.
select
    order_id,
    line_no,
    sku,
    quantity,
    unit_price,
    dbt_valid_from as changed_at,
    dbt_is_deleted = 'True' as is_deleted,
    batch_seq,
    step_id,
    loaded_at
from {{ ref('shop_order_line_snapshot') }}
where dbt_valid_to is null
