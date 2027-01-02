-- Step 2. Check the file before anything is paired: every date exists, every date lies in the month,
-- and opening balance plus all lines equals the closing balance the bank gives.
CREATE TABLE file_check AS
SELECT
  count(*) FILTER (WHERE type = 'LINE') AS lines,
  count(*) FILTER (WHERE type = 'LINE' AND day IS NULL) AS no_date,
  count(*) FILTER (WHERE type = 'LINE' AND day NOT BETWEEN :first_day AND :last_day) AS other_month,
  count(*) FILTER (WHERE day IS NULL OR day NOT BETWEEN :first_day AND :last_day) AS bad_dates,
  total(amount) FILTER (WHERE type = 'OPENING') + total(amount) FILTER (WHERE type = 'LINE')
    - total(amount) FILTER (WHERE type = 'CLOSING') AS balance_gap,
  max(first_no) FILTER (WHERE shaped) AS max_first,
  max(second_no) FILTER (WHERE shaped) AS max_second
FROM bank_line;

-- The first lines a person should look at.
CREATE TABLE bad_line AS
SELECT line_no, date_text, day FROM bank_line
WHERE type = 'LINE' AND (day IS NULL OR day NOT BETWEEN :first_day AND :last_day)
ORDER BY line_no LIMIT 3;
