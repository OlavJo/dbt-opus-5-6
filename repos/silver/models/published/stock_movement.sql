-- Every stock_movement once, however many times the source delivered it.
{{ config(materialized='incremental', unique_key=['movement_id'], on_schema_change='append_new_columns') }}

with new_rows as (
    select *
    from {{ ref('stg_wms__stock_movement') }}
    where rejection_reason is null
    {% if is_incremental() %}
        and batch_seq > (select coalesce(max(batch_seq), 0) from {{ this }})
    {% endif %}
)

select
    movement_id,
    item_code,
    movement_type,
    quantity,
    moved_at,
    {{ stored_by() }}
from new_rows
qualify row_number() over (partition by movement_id order by batch_seq desc, row_no desc) = 1
