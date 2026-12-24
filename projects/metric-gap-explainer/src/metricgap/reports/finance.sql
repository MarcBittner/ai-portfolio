-- Finance month end: program accounting
WITH spend AS (
    SELECT t.member_id, SUM(t.amount) AS spent
    FROM silver.card_purchases t
    WHERE t.status = 'SETTLED'
      AND t.posted_on >= DATE '2026-03-01' AND t.posted_on < DATE '2026-04-01'
    GROUP BY t.member_id
),
funded AS (
    SELECT member_id, SUM(funded) AS funded
    FROM silver.allowances
    WHERE benefit_month = DATE '2026-03-01'
    GROUP BY member_id
)
SELECT c.plan_id, 100.0 * SUM(s.spent) / SUM(f.funded) AS utilization
FROM funded f
INNER JOIN silver.coverage c
   ON f.member_id = c.member_id
  AND c.start_date <= DATE '2026-03-01' AND c.end_date >= DATE '2026-03-01'
LEFT JOIN spend s ON s.member_id = f.member_id
GROUP BY c.plan_id
