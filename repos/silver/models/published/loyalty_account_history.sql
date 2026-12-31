-- Every version of every loyalty_account. Join with as_at() to see it as it was at a point in time.
select
    dbt_scd_id as loyalty_account_version_id,
    account_no,
    full_name,
    email,
    loyalty_tier,
    joined_on,
    row_number() over (partition by account_no order by dbt_valid_from, dbt_updated_at) as version_no,
    dbt_valid_from as valid_from,
    dbt_valid_to as valid_to,
    dbt_valid_to is null as is_current,
    dbt_is_deleted = 'True' as is_deleted,
    batch_seq,
    step_id,
    loaded_at
from {{ ref('crm_loyalty_account_snapshot') }}
