-- Products as they are today, grouped the way Sales reports on them.
select
    sku,
    product_name,
    category,
    category_group,
    list_price,
    is_on_sale
from {{ ref('int_product_grouped') }}
