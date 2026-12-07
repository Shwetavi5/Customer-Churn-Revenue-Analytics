with source as (
    select * from {{ source('raw', 'customers') }}
)

select
    customer_id,
    gender,
    (senior_citizen = 1)                    as is_senior_citizen,
    {{ yes_no_to_bool('partner') }}         as has_partner,
    {{ yes_no_to_bool('dependents') }}      as has_dependents,
    tenure_months::int                      as tenure_months,
    {{ yes_no_to_bool('churn') }}           as is_churned,
    _loaded_at
from source
