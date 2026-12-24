{{ config(materialized='incremental', incremental_strategy='merge', unique_key=['clinic_id', 'month_start'],
          meta={'partition_by': 'month_start', 'minutes': {'fixed': 4, 'per_day': 4}}) }}
select
    d.clinic_id, c.region,
    cast(date_trunc('month', d.upload_date) as date) as month_start,
    sum(d.sessions) as sessions,
    round(sum(d.worn_hours) / sum(d.sessions) / 24, 2) as avg_worn_days
from {{ ref('clinic_wear_daily') }} d
join {{ ref('dim_clinics') }} c on c.clinic_id = d.clinic_id
group by all
