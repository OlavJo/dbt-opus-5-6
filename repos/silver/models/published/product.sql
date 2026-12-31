-- Latest known version of every product. Deleted keys stay, flagged by is_deleted.
select
    sku,
    product_name,
    category,
    unit_price,
    dbt_valid_from as changed_at,
    dbt_is_deleted = 'True' as is_deleted,
    batch_seq,
    step_id,
    loaded_at
from {{ ref('shop_product_snapshot') }}
where dbt_valid_to is null
