-- Lifetime billing per customer, from monthly transactions.
select
    customer_id,
    count(*)                        as months_billed,
    sum(amount)                     as lifetime_revenue,
    round(avg(amount), 2)           as avg_monthly_billed,
    min(billing_month)              as first_billing_month,
    max(billing_month)              as last_billing_month
from {{ ref('stg_transactions') }}
group by customer_id
