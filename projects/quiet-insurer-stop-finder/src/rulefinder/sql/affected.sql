SELECT bill_no, site, test_day, reason, addition,
       CASE WHEN status = 'refused' THEN 'refused' ELSE 'no answer yet' END AS answer
FROM state_now
WHERE insurer = :insurer AND test = :test AND test_day >= :since
  AND (status = 'open' OR (status = 'refused' AND reason = :reason))
ORDER BY status DESC, test_day, bill_no
