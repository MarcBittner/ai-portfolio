-- Bills old enough to count, by day of the test, with the refusals inside the same number of days for each reason.
SELECT insurer, site, test, test_day, COUNT(*) AS bills,
       SUM(hit AND reason = 4) AS r4, SUM(hit AND reason = 50) AS r50, SUM(hit AND reason = 197) AS r197
FROM state WHERE counted
GROUP BY insurer, site, test, test_day
ORDER BY test_day
