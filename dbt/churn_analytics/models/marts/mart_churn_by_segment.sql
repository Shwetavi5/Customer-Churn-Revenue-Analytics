-- Churn and revenue by segment, one row per (segment_type, segment_value).
-- Answers: which segments churn most, and how much MRR do they take with them?
{% set segments = [
    ('Contract type',      'contract_type'),
    ('Payment method',     'payment_method'),
    ('Tenure group',       'tenure_group'),
    ('Internet service',   'internet_service'),
    ('Charge band',        'charge_band'),
    ('Senior citizen',     "case when is_senior_citizen then 'Senior' else 'Non-senior' end"),
    ('Paperless billing',  "case when has_paperless_billing then 'Paperless' else 'Paper' end"),
    ('Protection/support', "case when has_protection_or_support then 'Has security or tech support' else 'Neither' end"),
    ('Risk tier',          'churn_risk_tier'),
] %}

with customers as (
    select * from {{ ref('dim_customers') }}
),

overall as (
    select
        cast(avg({{ bool_to_int('is_churned') }}) as decimal(18, 6))           as overall_churn_rate,
        sum(monthly_charges)                    as total_mrr,
        sum(case when is_churned then monthly_charges else 0 end) as total_churned_mrr
    from customers
),

segmented as (
    {% for label, expr in segments %}
    select
        '{{ label }}'                           as segment_type,
        cast({{ expr }} as varchar)                      as segment_value,
        count(*)                                as customers,
        sum({{ bool_to_int('is_churned') }})                    as churned_customers,
        sum(monthly_charges)                    as mrr,
        sum(case when is_churned then monthly_charges else 0 end) as churned_mrr,
        avg(tenure_months)                      as avg_tenure_months,
        avg(monthly_charges)                    as avg_monthly_charges
    from customers
    group by 1, 2
    {% if not loop.last %}union all{% endif %}
    {% endfor %}
)

select
    s.segment_type,
    s.segment_value,
    s.customers,
    s.churned_customers,
    round({{ to_decimal('s.churned_customers') }} / s.customers, 4)            as churn_rate,
    round(({{ to_decimal('s.churned_customers') }} / s.customers)
          / nullif(o.overall_churn_rate, 0), 2)                     as churn_rate_lift,
    s.mrr,
    s.churned_mrr,
    round(s.churned_mrr / nullif(o.total_churned_mrr, 0), 4)        as share_of_churned_mrr,
    round(s.avg_tenure_months, 1)                                   as avg_tenure_months,
    round(s.avg_monthly_charges, 2)                                 as avg_monthly_charges
from segmented s
cross join overall o
order by s.segment_type, churn_rate desc
