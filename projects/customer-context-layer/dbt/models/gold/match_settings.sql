{{ config(materialized='table') }}
select cast(0.95 as double) as auto_merge_at
