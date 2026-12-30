-- Customers as they are today, with their loyalty tier where they have one.
select
    customer.customer_id,
    customer.first_name || ' ' || customer.last_name as customer_name,
    customer.city,
    iff(account.is_deleted, null, account.loyalty_tier) as loyalty_tier,
    customer.marketing_opt_in and not customer.is_deleted as may_be_contacted,
    not customer.is_deleted as is_active
from {{ source('silver', 'customer') }} as customer
left join {{ source('silver', 'xref_customer') }} as xref_customer
    on xref_customer.customer_id = customer.customer_id
left join {{ source('silver', 'loyalty_account') }} as account
    on account.account_no = xref_customer.account_no
