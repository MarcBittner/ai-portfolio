CREATE TABLE dim_program (program_code TEXT PRIMARY KEY, program_name TEXT);
CREATE TABLE dim_month (month TEXT PRIMARY KEY, month_start TEXT, month_end TEXT);

CREATE TABLE fact_premium AS
SELECT policy_number, program_code, month, state, effective_date, expiry_date,
       written_cents / 100.0 AS written_premium
FROM silver_premium;

-- One row per policy per month, earned by days on risk. Each month is rounded as a running total
-- so a full term adds back to the written premium exactly.
CREATE TABLE fact_earned AS
SELECT p.policy_number, p.program_code, m.month,
       (ROUND(p.written_cents * MAX(0, MIN(julianday(m.month_end), julianday(p.expiry_date))
                - julianday(p.effective_date) + 1) / (julianday(p.expiry_date) - julianday(p.effective_date) + 1))
      - ROUND(p.written_cents * MAX(0, MIN(julianday(m.month_start) - 1, julianday(p.expiry_date))
                - julianday(p.effective_date) + 1) / (julianday(p.expiry_date) - julianday(p.effective_date) + 1))
       ) / 100.0 AS earned_premium
FROM silver_premium p JOIN dim_month m
  ON p.effective_date <= m.month_end AND p.expiry_date >= m.month_start;

CREATE TABLE fact_claim AS
SELECT c.claim_number, c.policy_number, p.program_code, c.month, c.loss_date,
       c.paid_cents / 100.0 AS paid, c.reserve_cents / 100.0 AS case_reserve
FROM silver_claim c JOIN silver_premium p USING (policy_number);
