-- Each segment_type must partition the full customer base.
with total as (select count(*) as n from {{ ref('dim_customers') }})
select m.segment_type, sum(m.customers) as segment_total, t.n
from {{ ref('mart_churn_by_segment') }} m
cross join total t
group by m.segment_type, t.n
having sum(m.customers) <> t.n
