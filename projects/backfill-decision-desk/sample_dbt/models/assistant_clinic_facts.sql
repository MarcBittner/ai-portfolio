{{ config(materialized='incremental', incremental_strategy='merge', unique_key=['clinic_id', 'upload_date'],
          meta={'partition_by': 'upload_date', 'minutes': {'fixed': 10, 'per_day': 18}}) }}
select
    clinic_id, upload_date,
    'Clinic ' || clinic_id || ' averaged ' || avg_worn_days_28d || ' days of wear over the 28 days to '
        || upload_date || ', from ' || sessions_28d || ' returned monitors.' as fact
from {{ ref('clinic_wear_28d') }}
