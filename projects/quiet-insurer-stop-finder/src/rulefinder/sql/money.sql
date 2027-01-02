-- What this insurer agreed to pay for this test in the 90 days before the change. Never the price on the bill.
SELECT allowed FROM state
WHERE insurer = :insurer AND test = :test AND status = 'paid' AND allowed > 0
  AND test_day >= date(:since, '-90 days') AND test_day < :since
ORDER BY allowed
