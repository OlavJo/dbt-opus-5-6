-- Which loyalty account belongs to which shop customer. The two systems share only an email address.
-- When several accounts share an address, the longest-standing one wins.
select
    customer.customer_id,
    account.account_no,
    'email' as matched_on
from {{ ref('customer') }} as customer
inner join {{ ref('loyalty_account') }} as account
    on account.email = customer.email
qualify row_number() over (
    partition by customer.customer_id
    order by account.is_deleted, account.joined_on, account.account_no
) = 1
