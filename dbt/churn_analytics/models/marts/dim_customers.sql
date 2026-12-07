-- Customer-level table for Tableau: attributes, revenue and a transparent,
-- rule-based churn-risk score (no ML; each point maps to a churn driver seen
-- in mart_churn_by_segment).
with base as (
    select * from {{ ref('int_customer_subscriptions') }}
),

revenue as (
    select * from {{ ref('int_customer_revenue') }}
),

scored as (
    select
        b.*,
        coalesce(r.months_billed, 0)            as months_billed,
        coalesce(r.lifetime_revenue, 0)         as lifetime_revenue,
        r.first_billing_month,
        r.last_billing_month,
        (
              case when b.contract_type = 'Month-to-month' then 3 else 0 end
            + case when b.payment_method = 'Electronic check' then 2 else 0 end
            + case when b.tenure_months < {{ var('at_risk_max_tenure_months') }} then 2 else 0 end
            + case when b.internet_service = 'Fiber optic' then 1 else 0 end
            + case when b.has_internet_service and not b.has_protection_or_support then 1 else 0 end
            + case when b.is_senior_citizen then 1 else 0 end
            + case when b.has_paperless_billing then 1 else 0 end
        )                                       as churn_risk_score
    from base b
    left join revenue r
        on b.customer_id = r.customer_id
)

select
    *,
    case
        when churn_risk_score >= 7 then 'High'
        when churn_risk_score >= 4 then 'Medium'
        else 'Low'
    end                                         as churn_risk_tier,
    (monthly_charges >= {{ var('high_value_monthly_charges') }}) as is_high_value,
    case when is_churned then 'Churned' else 'Retained' end      as churn_label
from scored
