-- Churned subscriptions must have an end month; active ones must not.
select subscription_id, subscription_status, end_month
from {{ ref('stg_subscriptions') }}
where (subscription_status = 'Churned' and end_month is null)
   or (subscription_status = 'Active'  and end_month is not null)
