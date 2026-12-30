-- Every product with its reporting group. A category with no agreed group stays empty and is
-- caught by a check here, before any published table is rebuilt.
select
    product.sku,
    product.product_name,
    product.category,
    category_group.category_group,
    product.unit_price as list_price,
    not product.is_deleted as is_on_sale
from {{ source('silver', 'product') }} as product
left join {{ ref('category_group') }} as category_group
    on category_group.category = product.category
