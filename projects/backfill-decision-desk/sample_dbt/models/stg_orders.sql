{{ config(materialized='view') }}
select order_id, clinic_id, upper(payer) as payer, cast(order_date as date) as order_date
from {{ source('landing', 'orders') }}
