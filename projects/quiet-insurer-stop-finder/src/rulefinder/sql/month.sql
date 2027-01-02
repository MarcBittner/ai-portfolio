-- What teams commonly use: this month's refusal rate against the three months before, for each insurer and test.
SELECT insurer, test,
       SUM(age < :n + 30) AS now_bills, SUM(hit AND age < :n + 30) AS now_refused,
       SUM(age >= :n + 30) AS before_bills, SUM(hit AND age >= :n + 30) AS before_refused
FROM (SELECT insurer, test, hit, julianday(:day) - julianday(received_day) AS age FROM state WHERE counted)
WHERE age < :n + 120
GROUP BY insurer, test
