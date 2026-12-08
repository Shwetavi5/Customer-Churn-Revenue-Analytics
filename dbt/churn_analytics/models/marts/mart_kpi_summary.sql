-- One-row KPI header for dashboards.
with c as (
    select * from {{ ref('dim_customers') }}
)

select
    count(*)                                                            as total_customers,
    sum({{ bool_to_int('is_churned') }})                                                as churned_customers,
    count(*) - sum({{ bool_to_int('is_churned') }})                                     as retained_customers,
    round(cast(avg({{ bool_to_int('is_churned') }}) as decimal(18, 6)), 4)                             as churn_rate,
    sum(case when not is_churned then monthly_charges else 0 end)       as active_mrr,
    sum(case when is_churned then monthly_charges else 0 end)           as churned_mrr,
    round(sum(case when is_churned then monthly_charges else 0 end)
          / nullif(sum(monthly_charges), 0), 4)                         as mrr_churn_rate,
    sum(case when not is_churned and churn_risk_tier = 'High'
             then monthly_charges else 0 end)                           as high_risk_active_mrr,
    sum(case when not is_churned and churn_risk_tier = 'High'
             then 1 else 0 end)                                         as high_risk_active_customers,
    round(avg(case when not is_churned then monthly_charges end), 2)    as active_arpu,
    round(avg(tenure_months), 1)                                        as avg_tenure_months,
    sum(lifetime_revenue)                                               as total_lifetime_revenue,
    max(last_billing_month)                                             as snapshot_month
from c
