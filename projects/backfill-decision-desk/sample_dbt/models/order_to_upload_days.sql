{{ config(materialized='incremental', incremental_strategy='merge', unique_key='session_id',
          meta={'partition_by': 'upload_date', 'minutes': {'fixed': 5, 'per_day': 8}}) }}
select w.session_id, o.payer, w.upload_date, date_diff('day', o.order_date, w.upload_date) as days_to_upload
from {{ ref('fct_wear_sessions') }} w
join {{ ref('stg_orders') }} o on o.order_id = w.order_id
