-- One row per batch that planning still knows: the answer to "what happened to this batch?"
WITH live AS (SELECT * FROM events WHERE NOT is_deleted AND batch_id IS NOT NULL),
per_batch AS (
  SELECT
    batch_id,
    max(label) FILTER (WHERE kind = 'order') AS product,
    count(*) FILTER (WHERE kind = 'filled') AS fills,
    count(DISTINCT label) FILTER (WHERE kind = 'lab test') AS tests_reported,
    count(*) FILTER (WHERE kind = 'lab test' AND amount > limit_max) AS tests_failed,
    count(*) FILTER (WHERE kind = 'shipped') AS trips,
    count(*) FILTER (WHERE kind = 'shipped' AND amount > limit_max) AS warm_trips,
    count(*) FILTER (WHERE kind = 'complaint') AS complaints
  FROM live GROUP BY batch_id
)
SELECT
  batch_id, product, complaints,
  CASE
    WHEN tests_failed > 0 AND trips > 0 THEN 'Shipped, lab test failed'
    WHEN tests_failed > 0 THEN 'Hold, lab test failed'
    WHEN trips > 0 AND tests_reported < 2 THEN 'Shipped, lab result missing'
    WHEN warm_trips > 0 THEN 'Shipped, ran too warm'
    WHEN trips > 0 THEN 'Shipped, tests passed'
    WHEN tests_reported = 2 THEN 'Tests passed, not shipped'
    WHEN fills > 0 THEN 'Filled, waiting for the lab'
    ELSE 'Planned'
  END AS answer
FROM per_batch WHERE product IS NOT NULL ORDER BY batch_id;
