with source as (
    select * from {{ source('raw', 'subscriptions') }}
)

select
    subscription_id,
    customer_id,
    contract_type,
    payment_method,
    payment_method in ('Bank transfer (automatic)', 'Credit card (automatic)')
                                                    as is_auto_pay,
    {{ yes_no_to_bool('paperless_billing') }}       as has_paperless_billing,

    {{ yes_no_to_bool('phone_service') }}           as has_phone_service,
    {{ yes_no_to_bool('multiple_lines') }}          as has_multiple_lines,
    internet_service,
    (internet_service <> 'No')                      as has_internet_service,
    {{ yes_no_to_bool('online_security') }}         as has_online_security,
    {{ yes_no_to_bool('online_backup') }}           as has_online_backup,
    {{ yes_no_to_bool('device_protection') }}       as has_device_protection,
    {{ yes_no_to_bool('tech_support') }}            as has_tech_support,
    {{ yes_no_to_bool('streaming_tv') }}            as has_streaming_tv,
    {{ yes_no_to_bool('streaming_movies') }}        as has_streaming_movies,

    monthly_charges::numeric(10, 2)                 as monthly_charges,
    total_charges::numeric(12, 2)                   as total_charges,
    start_month::date                               as start_month,
    end_month::date                                 as end_month,
    status                                          as subscription_status,
    _loaded_at
from source
