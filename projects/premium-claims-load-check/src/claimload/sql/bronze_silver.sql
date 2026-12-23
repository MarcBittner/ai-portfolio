CREATE TABLE bronze_premium (line_id TEXT PRIMARY KEY, month TEXT, policy_number TEXT, program_code TEXT, state TEXT,
  effective_date TEXT, expiry_date TEXT, written_premium TEXT);
CREATE TABLE bronze_claim (line_id TEXT PRIMARY KEY, month TEXT, claim_number TEXT, policy_number TEXT, loss_date TEXT,
  paid_amount TEXT, case_reserve TEXT);

-- Money is kept in whole cents so control totals tie exactly.
CREATE VIEW typed_premium AS
SELECT line_id, month, TRIM(policy_number) AS policy_number, program_code, UPPER(TRIM(state)) AS state,
       effective_date, expiry_date,
       CAST(ROUND(CAST(REPLACE(written_premium, ',', '') AS REAL) * 100) AS INTEGER) AS written_cents
FROM bronze_premium;

CREATE VIEW typed_claim AS
SELECT line_id, month, claim_number, TRIM(policy_number) AS policy_number, loss_date,
       CAST(ROUND(CAST(REPLACE(paid_amount, ',', '') AS REAL) * 100) AS INTEGER) AS paid_cents,
       CAST(ROUND(CAST(REPLACE(case_reserve, ',', '') AS REAL) * 100) AS INTEGER) AS reserve_cents
FROM bronze_claim;

CREATE TABLE held_premium AS
WITH ranked AS (
  SELECT t.*, ROW_NUMBER() OVER (PARTITION BY policy_number ORDER BY month, line_id) AS copy_no FROM typed_premium t
)
SELECT line_id, month,
       CASE WHEN copy_no > 1 THEN 'Same policy sent twice'
            WHEN expiry_date <= effective_date THEN 'Expiry date is not after the effective date, ' || effective_date
            WHEN written_cents <= 0 THEN 'Premium is not a positive amount' END AS reason
FROM ranked
WHERE copy_no > 1 OR expiry_date <= effective_date OR written_cents <= 0;

CREATE TABLE silver_premium AS
SELECT * FROM typed_premium WHERE line_id NOT IN (SELECT line_id FROM held_premium);

CREATE TABLE held_claim AS
SELECT c.line_id, c.month,
       CASE WHEN p.policy_number IS NULL THEN 'No accepted policy has this number'
            WHEN c.loss_date NOT BETWEEN p.effective_date AND p.expiry_date THEN 'Loss date is outside the policy term, ' || p.effective_date || ' to ' || p.expiry_date
            WHEN c.paid_cents < 0 OR c.reserve_cents < 0 THEN 'Negative amount' END AS reason
FROM typed_claim c LEFT JOIN silver_premium p ON p.policy_number = c.policy_number
WHERE p.policy_number IS NULL OR c.loss_date NOT BETWEEN p.effective_date AND p.expiry_date
   OR c.paid_cents < 0 OR c.reserve_cents < 0;

CREATE TABLE silver_claim AS
SELECT * FROM typed_claim WHERE line_id NOT IN (SELECT line_id FROM held_claim);
