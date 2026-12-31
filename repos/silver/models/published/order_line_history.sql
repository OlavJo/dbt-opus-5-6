-- Every version of every order_line. Join with as_at() to see it as it was at a point in time.
select
    dbt_scd_id as order_line_version_id,
    order_id,
    line_no,
    sku,
    quantity,
    unit_price,
    row_number() over (partition by order_id, line_no order by dbt_valid_from, dbt_updated_at) as version_no,
    dbt_valid_from as valid_from,
    dbt_valid_to as valid_to,
    dbt_valid_to is null as is_current,
    dbt_is_deleted = 'True' as is_deleted,
    batch_seq,
    step_id,
    loaded_at
from {{ ref('shop_order_line_snapshot') }}
