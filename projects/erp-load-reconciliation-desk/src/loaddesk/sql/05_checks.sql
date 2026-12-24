-- name: unique_lines | Each invoice line appears once in the sales fact
SELECT invoice_id, line_no, COUNT(*) AS times_loaded, SUM(amount) AS amount_loaded
FROM fact_invoice_line
GROUP BY invoice_id, line_no
HAVING COUNT(*) > 1
ORDER BY invoice_id, line_no;

-- name: credit_sign | Credit memos reduce revenue
SELECT invoice_id, line_no, doc_type, amount
FROM fact_invoice_line
WHERE doc_type = 'CreditMemo' AND amount > 0
ORDER BY invoice_id;

-- name: rows_accounted | Every delivered invoice line reached the sales fact
SELECT s.invoice_id, s.line_no, s.customer_id, s.amount
FROM stg_invoice_line AS s
LEFT JOIN fact_invoice_line AS f USING (invoice_id, line_no)
WHERE f.invoice_id IS NULL
ORDER BY s.invoice_id, s.line_no;

-- name: known_customer | Every sale has a CRM account (warning only)
SELECT invoice_id, line_no, source_customer_id, amount
FROM fact_invoice_line
WHERE customer_key = 0
ORDER BY invoice_id, line_no;
