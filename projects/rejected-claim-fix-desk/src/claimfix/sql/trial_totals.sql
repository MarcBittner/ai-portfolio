SELECT kind,
       SUM(outcome <> 'passed') AS drafted,
       SUM(outcome = 'wrong')   AS wrong,
       SUM(outcome = 'passed')  AS passed,
       COUNT(DISTINCT week)     AS weeks
FROM trial
GROUP BY kind
ORDER BY kind;
