{{ config(materialized='incremental', incremental_strategy='delete+insert', unique_key=['firmware', 'upload_date'],
          meta={'partition_by': 'upload_date', 'minutes': {'fixed': 4, 'per_day': 6}}) }}
select firmware, upload_date, count(*) as sessions, sum(gap_minutes) as gap_minutes
from {{ ref('fct_wear_sessions') }}
group by firmware, upload_date
