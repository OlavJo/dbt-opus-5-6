-- Every version of every customer. Join with as_at() to see it as it was at a point in time.
select
    dbt_scd_id as customer_version_id,
    customer_id,
    first_name,
    last_name,
    email,
    street,
    city,
    postcode,
    marketing_opt_in,
    registered_at,
    row_number() over (partition by customer_id order by dbt_valid_from, dbt_updated_at) as version_no,
    dbt_valid_from as valid_from,
    dbt_valid_to as valid_to,
    dbt_valid_to is null as is_current,
    dbt_is_deleted = 'True' as is_deleted,
    batch_seq,
    step_id,
    loaded_at
from {{ ref('shop_customer_snapshot') }}
