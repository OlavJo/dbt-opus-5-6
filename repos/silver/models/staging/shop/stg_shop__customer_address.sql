-- Every accepted row landed for shop.customer_address: typed, checked, nothing removed.
select
    {{ typed('customer_id', 'varchar') }} as customer_id,
    {{ typed('street', 'varchar') }} as street,
    {{ typed('city', 'varchar') }} as city,
    {{ typed('postcode', 'varchar') }} as postcode,
    {{ audit_columns('change_records') }},
    {{ rejection_reason(required=['customer_id'], parsed={}) }} as rejection_reason
from {{ accepted_rows('shop', 'customer_address') }}
