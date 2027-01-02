SELECT date(test_day, '-' || ((CAST(strftime('%w', test_day) AS INTEGER) + 6) % 7) || ' days') AS week,
       SUM(status = 'refused') AS refused, SUM(status = 'paid') AS paid, SUM(status = 'open') AS open
FROM state WHERE insurer = :insurer AND test = :test
GROUP BY week ORDER BY week
