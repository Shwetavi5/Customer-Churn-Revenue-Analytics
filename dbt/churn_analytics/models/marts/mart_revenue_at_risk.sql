-- Revenue already lost to churn vs. revenue at risk from active customers,
-- by risk tier and contract. Feeds the "Revenue at Risk" dashboard.
with customers as (
    select * from {{ ref('dim_customers') }}
)

select
    case when is_churned then 'Lost (churned)' else 'Active' end   as revenue_status,
    churn_risk_tier,
    contract_type,
    count(*)                                                        as customers,
    sum(monthly_charges)                                            as mrr,
    sum(monthly_charges) * 12                                       as annualized_revenue,
    round(avg(monthly_charges), 2)                                  as avg_monthly_charges,
    sum(lifetime_revenue)                                           as lifetime_revenue,
    sum(case when is_high_value then 1 else 0 end)                  as high_value_customers
from customers
group by 1, 2, 3
order by 1, 2, 3
