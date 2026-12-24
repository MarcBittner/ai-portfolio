-- One row per delivered invoice line. The three switches in load_rules are the repairs.
CREATE TABLE fact_invoice_line AS
SELECT
    s.invoice_id,
    s.line_no,
    s.doc_type,
    s.customer_id AS source_customer_id,
    COALESCE(c.customer_key, 0) AS customer_key,
    i.item_key,
    d.date_key,
    s.qty,
    CASE
        WHEN r.credits_subtract AND s.doc_type = 'CreditMemo' THEN -s.amount
        ELSE s.amount
    END AS amount
FROM stg_invoice_line AS s
CROSS JOIN load_rules AS r
JOIN dim_item AS i ON i.item = s.item
JOIN dim_date AS d ON d.full_date = s.invoice_date
LEFT JOIN dim_customer AS c ON c.customer_id = s.customer_id
WHERE (NOT r.newest_copy_only OR s.copy_no = 1)
  AND (r.keep_unknown_customers OR c.customer_key IS NOT NULL);
