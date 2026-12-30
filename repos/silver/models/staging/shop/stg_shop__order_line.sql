-- Every accepted row landed for shop.order_line: typed, checked, nothing removed.
select
    {{ typed('order_id', 'varchar') }} as order_id,
    {{ typed('line_no', 'number(10,0)') }} as line_no,
    {{ typed('sku', 'varchar') }} as sku,
    {{ typed('quantity', 'number(10,0)') }} as quantity,
    {{ typed('unit_price', 'number(12,2)') }} as unit_price,
    {{ audit_columns('change_records') }},
    {{ rejection_reason(required=['order_id', 'line_no'], parsed={'line_no': 'number(10,0)', 'quantity': 'number(10,0)', 'unit_price': 'number(12,2)'}) }} as rejection_reason
from {{ accepted_rows('shop', 'order_line') }}
