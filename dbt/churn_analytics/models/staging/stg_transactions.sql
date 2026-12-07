with source as (
    select * from {{ source('raw', 'transactions') }}
)

select
    transaction_id,
    customer_id,
    subscription_id,
    billing_month::date             as billing_month,
    amount::numeric(10, 2)          as amount,
    payment_method,
    _loaded_at
from source
