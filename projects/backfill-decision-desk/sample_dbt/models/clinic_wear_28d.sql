{{ config(materialized='incremental', incremental_strategy='delete+insert', unique_key=['clinic_id', 'upload_date'],
          meta={'partition_by': 'upload_date', 'minutes': {'fixed': 5, 'per_day': 9}}) }}
with rolling as (
    select
        clinic_id, upload_date,
        sum(sessions) over last_28d as sessions_28d,
        sum(worn_hours) over last_28d as worn_hours_28d
    from {{ ref('clinic_wear_daily') }}
    window last_28d as (
        partition by clinic_id order by upload_date
        range between interval 27 day preceding and current row
    )
)
select
    clinic_id, upload_date, sessions_28d,
    round(worn_hours_28d / sessions_28d / 24, 2) as avg_worn_days_28d
from rolling
