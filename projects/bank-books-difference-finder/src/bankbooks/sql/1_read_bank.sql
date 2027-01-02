-- Step 1. Read the bank's file. Which number is the day comes from a setting, not from this step.
-- A date counts only when date() gives it back unchanged: date('2026-02-31') answers 2026-03-03.
CREATE TABLE bank_line AS
WITH reading AS (
  SELECT day_month FROM bank_format
  WHERE account = :account AND holds_from <= :first_day
  ORDER BY holds_from DESC LIMIT 1
),
parts AS (
  SELECT line_no, type, date_text, description, NULLIF(check_no, '') AS check_no,
         CAST(REPLACE(amount_text, '.', '') AS INTEGER) AS amount,
         date_text GLOB '[0-9][0-9]/[0-9][0-9]/[0-9][0-9][0-9][0-9]' AS shaped,
         CAST(substr(date_text, 1, 2) AS INTEGER) AS first_no,
         CAST(substr(date_text, 4, 2) AS INTEGER) AS second_no,
         substr(date_text, 7, 4) || '-' ||
           CASE day_month WHEN 'DMY' THEN substr(date_text, 4, 2) ELSE substr(date_text, 1, 2) END || '-' ||
           CASE day_month WHEN 'DMY' THEN substr(date_text, 1, 2) ELSE substr(date_text, 4, 2) END AS written
  FROM raw_bank, reading
)
SELECT line_no, type, date_text, description, check_no, amount, shaped, first_no, second_no,
       CASE WHEN shaped AND date(written) = written THEN written END AS day
FROM parts;
