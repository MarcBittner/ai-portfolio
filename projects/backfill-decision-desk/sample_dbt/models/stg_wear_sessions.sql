{{ config(materialized='view') }}
select
    session_id, patch_id, order_id, clinic_id, firmware,
    cast(upload_date as date) as upload_date,
    worn_hours, gap_minutes
from {{ source('landing', 'wear_sessions') }}
