WITH w AS (SELECT program_code, SUM(written_premium) AS written FROM fact_premium GROUP BY program_code),
     e AS (SELECT program_code, SUM(earned_premium) AS earned FROM fact_earned GROUP BY program_code),
     c AS (SELECT program_code, SUM(paid) AS paid, SUM(paid + case_reserve) AS incurred,
                  COUNT(DISTINCT claim_number) AS claims FROM fact_claim GROUP BY program_code)
SELECT d.program_name AS program, COALESCE(w.written, 0) AS written, COALESCE(e.earned, 0) AS earned,
       COALESCE(c.paid, 0) AS paid, COALESCE(c.incurred, 0) AS incurred, COALESCE(c.claims, 0) AS claims,
       c.incurred / NULLIF(e.earned, 0) AS loss_ratio
FROM dim_program d
LEFT JOIN w USING (program_code) LEFT JOIN e USING (program_code) LEFT JOIN c USING (program_code)
ORDER BY d.program_name;
