-- loyalty_account as the source system describes it now: one row per key.
with account as (
    {{ latest_copy(ref('stg_crm__account'), key=['account_no']) }}
)

select
    account_no,
    full_name,
    email,
    loyalty_tier,
    joined_on,
    effective_at,
    {{ stored_by() }},
    {{ row_hash(['full_name', 'email', 'loyalty_tier', 'joined_on']) }} as row_hash
from account
where not is_deleted
