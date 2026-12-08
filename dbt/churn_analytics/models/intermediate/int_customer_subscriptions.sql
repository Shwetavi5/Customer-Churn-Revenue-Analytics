-- One row per customer: who they are + what they subscribe to + derived segments.
with customers as (
    select * from {{ ref('stg_customers') }}
),

subscriptions as (
    select * from {{ ref('stg_subscriptions') }}
)

select
    c.customer_id,
    s.subscription_id,
    c.gender,
    c.is_senior_citizen,
    c.has_partner,
    c.has_dependents,
    c.tenure_months,
    {{ tenure_group('c.tenure_months') }}       as tenure_group,
    {{ tenure_group_order('c.tenure_months') }} as tenure_group_order,
    c.is_churned,

    s.contract_type,
    s.payment_method,
    s.is_auto_pay,
    s.has_paperless_billing,
    s.has_phone_service,
    s.has_multiple_lines,
    s.internet_service,
    s.has_internet_service,
    s.has_online_security,
    s.has_online_backup,
    s.has_device_protection,
    s.has_tech_support,
    s.has_streaming_tv,
    s.has_streaming_movies,
    (
        {{ bool_to_int('s.has_online_security') }} + {{ bool_to_int('s.has_online_backup') }}
        + {{ bool_to_int('s.has_device_protection') }} + {{ bool_to_int('s.has_tech_support') }}
        + {{ bool_to_int('s.has_streaming_tv') }} + {{ bool_to_int('s.has_streaming_movies') }}
    )                                           as addon_service_count,
    (s.has_online_security or s.has_tech_support) as has_protection_or_support,

    s.monthly_charges,
    s.total_charges,
    case
        when s.monthly_charges < 35 then 'Low (<$35)'
        when s.monthly_charges < 70 then 'Mid ($35-70)'
        else 'High ($70+)'
    end                                         as charge_band,
    s.start_month,
    s.end_month,
    s.subscription_status
from customers c
join subscriptions s
    on c.customer_id = s.customer_id
