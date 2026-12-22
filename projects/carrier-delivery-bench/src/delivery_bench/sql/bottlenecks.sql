-- Hours and waiting per repeated delivery step, ranked by hours.
WITH per_step AS (
  SELECT step,
         sum(hours) AS hours,
         count(*) AS runs,
         count(DISTINCT carrier) AS carriers,
         percentile_cont(0.5) WITHIN GROUP (ORDER BY wait_days) AS median_wait_days
  FROM task_log
  GROUP BY step
)
SELECT s.code, s.name, s.automation, s.saving_pct, s.automated,
       p.runs::int AS runs, p.carriers::int AS carriers,
       round(p.hours)::int AS hours,
       round((100 * p.hours / sum(p.hours) OVER ())::numeric)::int AS share_pct,
       round(p.median_wait_days::numeric, 1)::float AS median_wait_days,
       round(p.hours * s.saving_pct / 100)::int AS hours_saved
FROM per_step p
JOIN step s ON s.code = p.step
ORDER BY rank() OVER (ORDER BY p.hours DESC), s.code
