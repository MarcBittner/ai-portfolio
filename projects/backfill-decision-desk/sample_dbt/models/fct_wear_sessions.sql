{{ config(materialized='incremental', incremental_strategy='merge', unique_key='session_id',
          meta={'partition_by': 'upload_date', 'minutes': {'fixed': 6, 'per_day': 27}}) }}
select
    session_id, patch_id, order_id, clinic_id, firmware, upload_date,
    worn_hours, round(worn_hours / 24, 2) as worn_days, gap_minutes
from {{ ref('stg_wear_sessions') }}
{% if is_incremental() %} where upload_date > (select max(upload_date) from {{ this }}) {% endif %}
