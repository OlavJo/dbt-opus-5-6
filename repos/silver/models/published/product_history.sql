-- Every version of every product. Join with as_at() to see it as it was at a point in time.
select
    dbt_scd_id as product_version_id,
    sku,
    product_name,
    category,
    unit_price,
    row_number() over (partition by sku order by dbt_valid_from, dbt_updated_at) as version_no,
    dbt_valid_from as valid_from,
    dbt_valid_to as valid_to,
    dbt_valid_to is null as is_current,
    dbt_is_deleted = 'True' as is_deleted,
    batch_seq,
    step_id,
    loaded_at
from {{ ref('shop_product_snapshot') }}
