-- Star schema, rebuilt from the vault.
CREATE OR REPLACE TABLE dim_customer AS
SELECT h.customer_hk AS customer_key, h.tax_id,
  (SELECT s.name FROM sat_customer s WHERE s.customer_hk = h.customer_hk AND s.system = 'quoting'
   ORDER BY s.load_batch DESC LIMIT 1) AS customer_name,
  (SELECT string_agg(DISTINCT s.system || ': ' || s.name, ' / ' ORDER BY s.system || ': ' || s.name)
   FROM sat_customer s WHERE s.customer_hk = h.customer_hk) AS source_names
FROM hub_customer h;

-- Type 2: one row per contract rate period.
CREATE OR REPLACE TABLE dim_contract AS
SELECT md5(concat_ws('|', h.contract_id, s.effective_from)) AS contract_version_key, h.contract_hk, h.contract_id,
  s.customer_hk AS customer_key, s.rebate_rate, s.effective_from AS valid_from,
  coalesce(lead(s.effective_from) OVER (PARTITION BY h.contract_hk ORDER BY s.effective_from),
           DATE '9999-12-31') AS valid_to
FROM sat_contract s JOIN hub_contract h USING (contract_hk)
QUALIFY row_number() OVER (PARTITION BY h.contract_hk, s.effective_from ORDER BY s.load_batch DESC) = 1;

-- Grain: one row per invoice line.
CREATE OR REPLACE TABLE fact_sale AS
WITH current_line AS (
  SELECT * FROM sat_invoice_line $current
)
SELECT h.line_id, c.line_hk, l.customer_hk AS customer_key, d.contract_version_key,
  k.contract_id, c.sale_date, c.amount, d.rebate_rate,
  CAST(round(c.amount * d.rebate_rate, 2) AS DECIMAL(12,2)) AS rebate
FROM current_line c
JOIN hub_invoice_line h USING (line_hk)
JOIN (SELECT * FROM link_line_contract
      QUALIFY row_number() OVER (PARTITION BY line_hk ORDER BY load_batch DESC) = 1) l USING (line_hk)
LEFT JOIN (SELECT md5(key) AS contract_hk, key AS contract_id FROM
  (SELECT DISTINCT payload->>'contract' AS key FROM landing WHERE entity = 'invoice_line')) k
  ON k.contract_hk = l.contract_hk
LEFT JOIN dim_contract d ON d.contract_hk = l.contract_hk AND c.sale_date >= d.valid_from AND c.sale_date < d.valid_to
WHERE NOT c.is_deleted;
