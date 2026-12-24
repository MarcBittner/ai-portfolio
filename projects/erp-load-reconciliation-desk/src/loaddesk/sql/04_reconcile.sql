-- Warehouse revenue per month against the general ledger, with a running difference.
WITH warehouse AS (
    SELECT d.month, SUM(f.amount) AS amount
    FROM fact_invoice_line AS f
    JOIN dim_date AS d USING (date_key)
    GROUP BY d.month
)
SELECT
    l.month,
    l.amount AS ledger,
    COALESCE(w.amount, 0) AS warehouse,
    COALESCE(w.amount, 0) - l.amount AS difference,
    SUM(COALESCE(w.amount, 0) - l.amount) OVER (ORDER BY l.month) AS running_difference
FROM landing_ledger AS l
LEFT JOIN warehouse AS w USING (month)
ORDER BY l.month;
