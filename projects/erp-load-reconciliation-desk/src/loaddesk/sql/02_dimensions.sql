CREATE TABLE dim_customer AS
SELECT
    ROW_NUMBER() OVER (ORDER BY account_id) AS customer_key,
    account_id AS customer_id,
    name,
    industry,
    region
FROM landing_crm
UNION ALL
SELECT 0, 'UNKNOWN', 'Unknown customer', 'Unknown', 'Unknown';

CREATE TABLE dim_item AS
SELECT ROW_NUMBER() OVER (ORDER BY item) AS item_key, item
FROM (SELECT DISTINCT item FROM stg_invoice_line);

CREATE TABLE dim_date AS
SELECT DISTINCT
    CAST(strftime(invoice_date, '%Y%m%d') AS INTEGER) AS date_key,
    invoice_date AS full_date,
    strftime(invoice_date, '%Y-%m') AS month
FROM stg_invoice_line;
