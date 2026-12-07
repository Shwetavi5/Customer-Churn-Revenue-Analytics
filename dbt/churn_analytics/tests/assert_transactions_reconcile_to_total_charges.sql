-- Every customer's monthly transactions must add up to their TotalCharges.
select
    s.customer_id,
    s.total_charges,
    coalesce(r.lifetime_revenue, 0) as lifetime_revenue
from {{ ref('stg_subscriptions') }} s
left join {{ ref('int_customer_revenue') }} r
    on s.customer_id = r.customer_id
where abs(s.total_charges - coalesce(r.lifetime_revenue, 0)) > 0.01
