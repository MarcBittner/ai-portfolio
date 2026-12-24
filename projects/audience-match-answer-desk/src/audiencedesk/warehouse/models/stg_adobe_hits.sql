{{ config(materialized='incremental', unique_key='hit_id') }}
SELECT hit_id, visitor_id, hit_at, page, login_email_sha256, loaded_at
FROM {{ source('raw', 'adobe_hits') }}
WHERE coalesce(visitor_id, '') <> '' AND hit_at <= loaded_at
{% if is_incremental() %}
  AND loaded_at > (SELECT max(loaded_at) FROM {{ this }})
  AND hit_id NOT IN (SELECT hit_id FROM {{ this }})
{% endif %}
QUALIFY row_number() OVER (PARTITION BY hit_id ORDER BY loaded_at) = 1
