-- Latest known version of every stock_item. Deleted keys stay, flagged by is_deleted.
select
    item_code,
    item_description,
    bin_location,
    reorder_level,
    dbt_valid_from as changed_at,
    dbt_is_deleted = 'True' as is_deleted,
    batch_seq,
    step_id,
    loaded_at
from {{ ref('wms_stock_item_snapshot') }}
where dbt_valid_to is null
