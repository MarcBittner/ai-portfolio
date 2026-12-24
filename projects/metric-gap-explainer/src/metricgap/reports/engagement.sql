-- Member engagement dashboard: product team
WITH used AS (
    SELECT member_id, SUM(amount) AS used_amount
    FROM silver.card_purchases
    WHERE status IN ('PENDING', 'SETTLED')
      AND purchased_on BETWEEN DATE '2026-03-01' AND DATE '2026-03-31'
    GROUP BY 1
),
loaded AS (
    SELECT member_id, SUM(funded) AS loaded_amount
    FROM silver.allowances
    WHERE benefit_month = DATE '2026-03-01'
    GROUP BY 1
)
SELECT cov.plan_id,
       100.0 * SUM(used.used_amount) / SUM(loaded.loaded_amount) AS pct_used
FROM loaded
JOIN silver.coverage cov
  ON cov.member_id = loaded.member_id
 AND cov.start_date <= DATE '2026-03-01' AND cov.end_date >= DATE '2026-03-01'
JOIN used ON used.member_id = loaded.member_id
GROUP BY cov.plan_id
