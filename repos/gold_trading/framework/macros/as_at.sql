{# Join condition that picks the version of a record in force at a point in time.

     left join {{ source('silver', 'product_history') }} as product
         on product.sku = order_line.sku
         and {{ as_at('product', 'sales_order.ordered_at') }}

   Moments before the first version Silver saw use that first version, so no row is lost. #}

{% macro as_at(history_alias, moment) -%}
    (
        {{ history_alias }}.valid_from <= {{ moment }}
        or {{ history_alias }}.version_no = 1
    )
    and (
        {{ history_alias }}.valid_to > {{ moment }}
        or {{ history_alias }}.valid_to is null
    )
{%- endmacro %}
