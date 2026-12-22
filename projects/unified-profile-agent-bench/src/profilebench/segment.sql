-- Segment "high value with an open case": activated to the service queue.
SELECT profile_id, lifetime_value, open_cases
  FROM insight
 WHERE lifetime_value >= 500 AND open_cases > 0
 ORDER BY lifetime_value DESC
