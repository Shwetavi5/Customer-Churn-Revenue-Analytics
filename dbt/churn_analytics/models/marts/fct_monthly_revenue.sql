-- Month-level revenue and customer movement.
-- Note: the source is a single snapshot, so every churn event lands in the
-- snapshot month (customers who "left within the last month").
with txn as (
    select * from {{ ref('stg_transactions') }}
),

subs as (
    select * from {{ ref('stg_subscriptions') }}
),

monthly as (
    select
        billing_month,
        count(distinct customer_id)             as billed_customers,
        sum(amount)                             as revenue
    from txn
    group by billing_month
),

new_customers as (
    select start_month as billing_month, count(*) as new_customers
    from subs
    group by start_month
),

churned as (
    select
        end_month                               as billing_month,
        count(*)                                as churned_customers,
        sum(monthly_charges)                    as churned_mrr
    from subs
    where subscription_status = 'Churned'
    group by end_month
)

select
    m.billing_month,
    m.billed_customers,
    m.revenue,
    round(m.revenue / nullif(m.billed_customers, 0), 2)         as arpu,
    coalesce(n.new_customers, 0)                                as new_customers,
    coalesce(c.churned_customers, 0)                            as churned_customers,
    coalesce(c.churned_mrr, 0)                                  as churned_mrr,
    round({{ to_decimal('coalesce(c.churned_customers, 0)') }}
          / nullif(m.billed_customers, 0), 4)                   as monthly_churn_rate,
    sum(m.revenue) over (order by m.billing_month)              as cumulative_revenue,
    m.revenue - lag(m.revenue) over (order by m.billing_month)  as revenue_change
from monthly m
left join new_customers n on m.billing_month = n.billing_month
left join churned c on m.billing_month = c.billing_month
order by m.billing_month
