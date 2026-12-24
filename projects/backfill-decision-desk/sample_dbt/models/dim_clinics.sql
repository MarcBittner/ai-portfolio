{{ config(materialized='table', meta={'minutes': {'fixed': 3, 'per_day': 0}}) }}
select clinic_id, clinic_name, region from {{ source('landing', 'clinics') }}
