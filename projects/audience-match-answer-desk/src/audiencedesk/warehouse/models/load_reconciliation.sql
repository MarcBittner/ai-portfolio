WITH received AS (SELECT loaded_at, count(*) AS received FROM {{ source('raw', 'adobe_hits') }} GROUP BY 1),
kept AS (SELECT loaded_at, count(*) AS loaded FROM {{ ref('stg_adobe_hits') }} GROUP BY 1),
bad AS (SELECT loaded_at, count(*) AS rejected FROM {{ ref('rejected_adobe_hits') }} GROUP BY 1)
SELECT strftime(r.loaded_at, '%Y-%m-%d %H:%M') AS load_at, r.received, coalesce(k.loaded, 0) AS loaded,
       coalesce(b.rejected, 0) AS rejected,
       r.received - coalesce(k.loaded, 0) - coalesce(b.rejected, 0) AS replayed
FROM received r LEFT JOIN kept k USING (loaded_at) LEFT JOIN bad b USING (loaded_at)
ORDER BY r.loaded_at
