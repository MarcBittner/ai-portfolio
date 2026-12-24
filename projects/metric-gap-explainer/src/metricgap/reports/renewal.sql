-- Renewal deck: sales, for contract talks
WITH spend AS (
    SELECT p.member_id, SUM(p.amount) AS spent
    FROM silver.card_purchases p
    WHERE p.status = 'SETTLED' AND p.wallet <> 'transport'
      AND p.purchased_on >= DATE '2026-03-01' AND p.purchased_on < DATE '2026-04-01'
    GROUP BY p.member_id
),
funded AS (
    SELECT a.member_id, SUM(a.funded) AS funded
    FROM silver.allowances a
    WHERE a.benefit_month = DATE '2026-03-01' AND a.wallet <> 'transport'
    GROUP BY a.member_id
)
SELECT c.plan_id, 100.0 * SUM(s.spent) / SUM(f.funded) AS utilization
FROM funded f
JOIN silver.coverage c ON c.member_id = f.member_id
  AND c.start_date <= DATE '2026-03-01' AND c.end_date >= DATE '2026-03-01'
LEFT JOIN spend s ON s.member_id = f.member_id
GROUP BY c.plan_id
