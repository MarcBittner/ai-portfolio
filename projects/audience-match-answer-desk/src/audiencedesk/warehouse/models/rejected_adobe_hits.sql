SELECT hit_id, visitor_id, hit_at, page, loaded_at,
       CASE WHEN coalesce(visitor_id, '') = '' THEN 'no visitor id' ELSE 'time is after the file arrived' END AS reason
FROM {{ source('raw', 'adobe_hits') }}
WHERE coalesce(visitor_id, '') = '' OR hit_at > loaded_at
