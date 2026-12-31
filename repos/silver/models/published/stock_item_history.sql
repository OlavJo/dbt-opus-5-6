-- Every version of every stock_item. Join with as_at() to see it as it was at a point in time.
select
    dbt_scd_id as stock_item_version_id,
    item_code,
    item_description,
    bin_location,
    reorder_level,
    row_number() over (partition by item_code order by dbt_valid_from, dbt_updated_at) as version_no,
    dbt_valid_from as valid_from,
    dbt_valid_to as valid_to,
    dbt_valid_to is null as is_current,
    dbt_is_deleted = 'True' as is_deleted,
    batch_seq,
    step_id,
    loaded_at
from {{ ref('wms_stock_item_snapshot') }}
