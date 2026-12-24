{{ config(materialized='incremental', incremental_strategy='merge', unique_key='session_id',
          meta={'partition_by': 'upload_date', 'minutes': {'fixed': 3, 'per_day': 5}}) }}
select session_id, patch_id, clinic_id, upload_date, worn_hours
from {{ ref('fct_wear_sessions') }}
where worn_hours < 48
