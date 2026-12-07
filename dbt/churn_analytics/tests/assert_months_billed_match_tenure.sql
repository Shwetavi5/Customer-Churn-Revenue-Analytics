-- Customers with charges are billed once per month of tenure.
select c.customer_id, c.tenure_months, d.months_billed
from {{ ref('stg_customers') }} c
join {{ ref('dim_customers') }} d using (customer_id)
where d.total_charges > 0
  and c.tenure_months <> d.months_billed
