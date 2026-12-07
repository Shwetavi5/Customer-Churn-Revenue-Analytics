-- `dbt compile` renders this for ad-hoc use: top segments by churn lift.
select segment_type, segment_value, customers, churn_rate, churn_rate_lift, churned_mrr
from {{ ref('mart_churn_by_segment') }}
where customers >= 50
order by churn_rate_lift desc
limit 10
