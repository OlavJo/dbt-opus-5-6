-- Stock movements with a sign: positive adds to stock, negative takes from it.
-- Business rule: the warehouse records picks as positive numbers and adjustments with their own sign.
select
    movement.movement_id,
    movement.item_code,
    movement.movement_type,
    movement.moved_at,
    iff(movement.movement_type = 'PICK', -movement.quantity, movement.quantity) as stock_change
from {{ source('silver', 'stock_movement') }} as movement
