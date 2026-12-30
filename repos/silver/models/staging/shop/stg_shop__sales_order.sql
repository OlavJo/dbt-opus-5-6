-- Every accepted row landed for shop.sales_order: typed, checked, nothing removed.
select
    {{ typed('order_id', 'varchar') }} as order_id,
    {{ typed('customer_id', 'varchar') }} as customer_id,
    {{ typed('order_status', 'varchar') }} as order_status,
    {{ typed('ordered_at', 'timestamp_ntz') }} as ordered_at,
    {{ audit_columns('change_records') }},
    {{ rejection_reason(required=['order_id'], parsed={'ordered_at': 'timestamp_ntz'}) }} as rejection_reason
from {{ accepted_rows('shop', 'sales_order') }}
