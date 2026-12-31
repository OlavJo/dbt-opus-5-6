-- Latest known version of every loyalty_account. Deleted keys stay, flagged by is_deleted.
select
    account_no,
    full_name,
    email,
    loyalty_tier,
    joined_on,
    dbt_valid_from as changed_at,
    dbt_is_deleted = 'True' as is_deleted,
    batch_seq,
    step_id,
    loaded_at
from {{ ref('crm_loyalty_account_snapshot') }}
where dbt_valid_to is null
