-- New dashboard: benefit use by plan, draft from an analyst
SELECT cov.plan_id,
       100.0 * SUM(used.spent) / SUM(loaded.funded) AS benefit_use
FROM (
    SELECT member_id, SUM(funded) AS funded
    FROM silver.allowances
    WHERE benefit_month = DATE '2026-03-01'
    GROUP BY member_id
) loaded
JOIN silver.coverage cov
  ON cov.member_id = loaded.member_id
 AND cov.start_date <= DATE '2026-03-31'
 AND cov.end_date >= DATE '2026-03-01'
LEFT JOIN (
    SELECT member_id, SUM(amount) AS spent
    FROM silver.card_purchases
    WHERE status <> 'REVERSED'
      AND purchased_on BETWEEN DATE '2026-03-01' AND DATE '2026-03-31'
    GROUP BY member_id
) used ON used.member_id = loaded.member_id
GROUP BY cov.plan_id
