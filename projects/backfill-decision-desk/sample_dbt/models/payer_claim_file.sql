{{ config(materialized='incremental', incremental_strategy='append', unique_key='session_id',
          meta={'partition_by': 'upload_date', 'released': true, 'minutes': {'fixed': 4, 'per_day': 3}}) }}
select session_id, payer, upload_date, wear_class
from {{ ref('billable_sessions') }}
