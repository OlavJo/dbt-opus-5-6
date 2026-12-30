-- Every accepted row landed for wms.stock_item: typed, checked, nothing removed.
select
    {{ typed('item_code', 'varchar') }} as item_code,
    {{ typed('item_description', 'varchar') }} as item_description,
    {{ typed('bin_location', 'varchar') }} as bin_location,
    {{ typed('reorder_level', 'number(10,0)') }} as reorder_level,
    {{ audit_columns('full_copy') }},
    {{ rejection_reason(required=['item_code'], parsed={'reorder_level': 'number(10,0)'}) }} as rejection_reason
from {{ accepted_rows('wms', 'stock_item') }}
