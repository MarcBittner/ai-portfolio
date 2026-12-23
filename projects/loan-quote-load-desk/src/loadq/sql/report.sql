SELECT d.credit_band,
       count(*) AS applications,
       count(*) FILTER (WHERE f.offers > 0) AS with_offer,
       count(f.funded_at) AS funded,
       coalesce(sum(f.funded), 0) AS funded_amount,
       round(avg(f.best_apr), 2) AS avg_best_apr
FROM fact_application f
JOIN dim_borrower d ON {join}
GROUP BY d.credit_band
ORDER BY d.credit_band;
