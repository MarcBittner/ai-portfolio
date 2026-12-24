{{ config(materialized='incremental', incremental_strategy='merge', unique_key='session_id',
          meta={'partition_by': 'upload_date', 'minutes': {'fixed': 5, 'per_day': 15}}) }}
select
    w.session_id, w.clinic_id, o.payer, w.upload_date,
    case when w.worn_hours > 168 then 'over 7 days' else '2 to 7 days' end as wear_class
from {{ ref('fct_wear_sessions') }} w
join {{ ref('stg_orders') }} o on o.order_id = w.order_id
where w.worn_hours >= 48
