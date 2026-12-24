{{ config(severity='warn') }}
select claim_id from {{ ref('stg_claims') }} where cast(received_at as date) < service_date
