-- Idempotent intake: zero rows back means a duplicate; a row with a different md5 is a conflict.
INSERT INTO return_events (source, event_id, return_id, type, occurred_at, location, payload_md5)
VALUES ($1, $2, $3, $4, $5, $6, $7)
ON CONFLICT (source, event_id) DO NOTHING
RETURNING 1;

-- Apply to the return: each stage keeps its earliest timestamp, so arrival order does not matter.
INSERT INTO returns (return_id, location, dropped_off)
VALUES ($1, $2, $3)
ON CONFLICT (return_id) DO UPDATE
   SET dropped_off = LEAST(returns.dropped_off, EXCLUDED.dropped_off),
       location    = CASE WHEN returns.dropped_off IS NULL OR EXCLUDED.dropped_off < returns.dropped_off
                          THEN EXCLUDED.location ELSE returns.location END;

-- Stuck returns: reached a stage, waited past its limit for the next one.
SELECT return_id, location, 'dropped-not-picked-up' AS rule, now() - dropped_off AS age
  FROM returns WHERE dropped_off < now() - interval '48 hours' AND picked_up IS NULL
UNION ALL
SELECT return_id, location, 'in-transit-not-received', now() - picked_up
  FROM returns WHERE picked_up < now() - interval '7 days' AND received IS NULL
UNION ALL
SELECT return_id, location, 'received-not-refunded', now() - received
  FROM returns WHERE received < now() - interval '72 hours' AND refunded IS NULL
UNION ALL
SELECT return_id, location, 'initiated-never-dropped', now() - initiated
  FROM returns WHERE initiated < now() - interval '14 days' AND dropped_off IS NULL
ORDER BY age DESC;

-- Per-location roll-up.
SELECT location,
       count(*)                                                                    AS drop_offs,
       count(picked_up)                                                            AS picked_up,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM picked_up - dropped_off) / 3600) AS p50_h,
       percentile_cont(0.9) WITHIN GROUP (ORDER BY extract(epoch FROM picked_up - dropped_off) / 3600) AS p90_h
  FROM returns WHERE dropped_off IS NOT NULL GROUP BY location ORDER BY drop_offs DESC;
