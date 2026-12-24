-- Keep every delivered row and number the copies of each invoice line, newest first.
CREATE TABLE stg_invoice_line AS
SELECT
    invoice_id,
    CAST(line_no AS INTEGER) AS line_no,
    doc_type,
    customer_id,
    CAST(invoice_date AS DATE) AS invoice_date,
    item,
    CAST(qty AS INTEGER) AS qty,
    CAST(amount AS DECIMAL(12, 2)) AS amount,
    CAST(updated_at AS TIMESTAMP) AS updated_at,
    ROW_NUMBER() OVER (
        PARTITION BY invoice_id, line_no
        ORDER BY updated_at DESC
    ) AS copy_no
FROM landing_erp;
