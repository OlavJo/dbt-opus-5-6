-- Every accepted row landed for wms.stock_movement: typed, checked, nothing removed.
select
    {{ typed('movement_id', 'varchar') }} as movement_id,
    {{ typed('item_code', 'varchar') }} as item_code,
    {{ typed('movement_type', 'varchar') }} as movement_type,
    {{ typed('quantity', 'number(10,0)') }} as quantity,
    {{ typed('moved_at', 'timestamp_ntz') }} as moved_at,
    {{ audit_columns('append_only') }},
    {{ rejection_reason(required=['movement_id'], parsed={'quantity': 'number(10,0)', 'moved_at': 'timestamp_ntz'}) }} as rejection_reason
from {{ accepted_rows('wms', 'stock_movement') }}
