-- customer as the shop describes it now: one row per key.
-- The shop keeps the address in a separate table. Bringing it back together is entity resolution.
with customer as (
    {{ latest_change(ref('stg_shop__customer'), key=['customer_id']) }}
),

address as (
    {{ latest_change(ref('stg_shop__customer_address'), key=['customer_id']) }}
),

combined as (
    select
        customer.customer_id,
        customer.first_name,
        customer.last_name,
        customer.email,
        iff(address.is_deleted, null, address.street) as street,
        iff(address.is_deleted, null, address.city) as city,
        iff(address.is_deleted, null, address.postcode) as postcode,
        customer.marketing_opt_in,
        customer.registered_at,
        -- The version starts when the later of the two rows changed.
        greatest(customer.effective_at, coalesce(address.effective_at, customer.effective_at)) as effective_at,
        greatest(customer.batch_seq, coalesce(address.batch_seq, customer.batch_seq)) as batch_seq
    from customer
    left join address
        on address.customer_id = customer.customer_id
    where not customer.is_deleted
)

select
    * exclude (batch_seq),
    {{ stored_by() }},
    {{ row_hash([
        'first_name', 'last_name', 'email', 'street', 'city', 'postcode',
        'marketing_opt_in', 'registered_at'
    ]) }} as row_hash
from combined
