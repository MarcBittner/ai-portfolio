{{ config(severity='warn') }}
SELECT * FROM {{ ref('rejected_adobe_hits') }}
