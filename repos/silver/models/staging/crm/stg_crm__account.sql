-- Every accepted row landed for crm.account: typed, checked, nothing removed.
select
    {{ typed('account_no', 'varchar') }} as account_no,
    {{ typed('full_name', 'varchar') }} as full_name,
    lower({{ typed('email', 'varchar') }}) as email,
    upper({{ typed('loyalty_tier', 'varchar') }}) as loyalty_tier,
    {{ typed('joined_on', 'date DD/MM/YYYY') }} as joined_on,
    {{ audit_columns('full_copy') }},
    {{ rejection_reason(required=['account_no'], parsed={'joined_on': 'date DD/MM/YYYY'}) }} as rejection_reason
from {{ accepted_rows('crm', 'account') }}
