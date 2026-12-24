{{ config(materialized='incremental', incremental_strategy='append', unique_key=['clinic_id', 'upload_date'],
          meta={'partition_by': 'upload_date', 'minutes': {'fixed': 4, 'per_day': 7}}) }}
select
    clinic_id, upload_date,
    count(*) as sessions,
    sum(worn_hours) as worn_hours
from {{ ref('fct_wear_sessions') }}
{% if is_incremental() %} where upload_date > (select max(upload_date) from {{ this }}) {% endif %}
group by clinic_id, upload_date
