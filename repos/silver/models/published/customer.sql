-- Latest known version of every customer. Deleted keys stay, flagged by is_deleted.
select
    customer_id,
    first_name,
    last_name,
    email,
    street,
    city,
    postcode,
    marketing_opt_in,
    registered_at,
    dbt_valid_from as changed_at,
    dbt_is_deleted = 'True' as is_deleted,
    batch_seq,
    step_id,
    loaded_at
from {{ ref('shop_customer_snapshot') }}
where dbt_valid_to is null
