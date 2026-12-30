-- Every accepted row landed for shop.product: typed, checked, nothing removed.
select
    {{ typed('sku', 'varchar') }} as sku,
    {{ typed('product_name', 'varchar') }} as product_name,
    {{ typed('category', 'varchar') }} as category,
    {{ typed('unit_price', 'number(12,2)') }} as unit_price,
    {{ audit_columns('change_records') }},
    {{ rejection_reason(required=['sku'], parsed={'unit_price': 'number(12,2)'}) }} as rejection_reason
from {{ accepted_rows('shop', 'product') }}
