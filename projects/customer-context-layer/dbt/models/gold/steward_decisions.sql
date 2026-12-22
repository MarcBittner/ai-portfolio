{{ config(materialized='table') }}
select cast(null as varchar) as record_a, cast(null as varchar) as record_b, cast(null as varchar) as decision
where false
