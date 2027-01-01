-- Has this work been paid already, on any loan of the same builder? The number of the bill is not compared:
-- the tradesperson, the dates of work, the total and every work line with its amount are.
WITH this_line (work_key, cents, n) AS (
  SELECT json_extract(value, '$[0]'), json_extract(value, '$[1]'), count(*)
  FROM json_each(:lines) GROUP BY 1, 2
)
SELECT p.id, p.loan_id, p.number, p.number_key, p.place_key, p.paid_on,
       (SELECT coalesce(sum(cents), 0) FROM paid_use u WHERE u.bill_id = p.id) AS used_cents
FROM paid_bill p
JOIN loan l ON l.id = p.loan_id
WHERE l.builder = (SELECT builder FROM loan WHERE id = :loan)
  AND p.trade_key = :trade
  AND p.work_from = :work_from AND p.work_to = :work_to
  AND p.total_cents = :total
  AND NOT EXISTS (
    SELECT work_key, cents, count(*) FROM paid_line WHERE bill_id = p.id GROUP BY 1, 2
    EXCEPT SELECT work_key, cents, n FROM this_line)
  AND NOT EXISTS (
    SELECT work_key, cents, n FROM this_line
    EXCEPT SELECT work_key, cents, count(*) FROM paid_line WHERE bill_id = p.id GROUP BY 1, 2)
ORDER BY p.paid_on
