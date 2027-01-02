-- Days past deals spent in each step: from the day its first paper could be picked up
-- to the day its last one was reviewed, then the middle value over the deals.
WITH per_deal AS (
    SELECT deal, step, MAX(reviewed_on) - MIN(ready_on) AS days
    FROM events
    GROUP BY deal, step
),
ranked AS (
    SELECT step, days,
           ROW_NUMBER() OVER (PARTITION BY step ORDER BY days) AS place,
           COUNT(*) OVER (PARTITION BY step) AS deals
    FROM per_deal
)
SELECT step, AVG(days) AS days
FROM ranked
WHERE place IN ((deals + 1) / 2, (deals + 2) / 2)
GROUP BY step
ORDER BY step;
