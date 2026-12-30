-- Every accepted row landed for shop.customer: typed, checked, nothing removed.
select
    {{ typed('customer_id', 'varchar') }} as customer_id,
    {{ typed('first_name', 'varchar') }} as first_name,
    {{ typed('last_name', 'varchar') }} as last_name,
    lower({{ typed('email', 'varchar') }}) as email,
    {{ typed('marketing_opt_in', 'boolean') }} as marketing_opt_in,
    {{ typed('registered_at', 'timestamp_ntz') }} as registered_at,
    {{ audit_columns('change_records') }},
    {{ rejection_reason(required=['customer_id'], parsed={'marketing_opt_in': 'boolean', 'registered_at': 'timestamp_ntz'}) }} as rejection_reason
from {{ accepted_rows('shop', 'customer') }}
