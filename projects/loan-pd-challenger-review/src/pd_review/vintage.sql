-- Monthly vintage report. Definitions: delinquent = 60 or more days past due within 12 months on book;
-- charge-off = balance written off; rates are over originated dollars in the same vintage.
SELECT substr(vintage, 1, 4) || '-Q' || ((CAST(substr(vintage, 6, 2) AS INTEGER) + 2) / 3) AS quarter,
       COUNT(*)                                                        AS loans,
       ROUND(SUM(loan_amount) / 1e6, 2)                                AS originated_musd,
       ROUND(100.0 * AVG(default_12m), 2)                              AS dq60_pct,
       ROUND(100.0 * SUM(chargeoff_amount) / SUM(loan_amount), 2)      AS chargeoff_pct,
       ROUND(100.0 * AVG(thin_file), 1)                                AS thin_file_pct
FROM loans
GROUP BY quarter
ORDER BY quarter;
