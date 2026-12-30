-- Which warehouse item is which shop product. The codes differ only in punctuation: TNT 001, TNT-001.
select
    product.sku,
    stock_item.item_code,
    'code' as matched_on
from {{ ref('product') }} as product
inner join {{ ref('stock_item') }} as stock_item
    on replace(stock_item.item_code, ' ', '-') = product.sku
qualify row_number() over (partition by product.sku order by stock_item.is_deleted, stock_item.item_code) = 1
