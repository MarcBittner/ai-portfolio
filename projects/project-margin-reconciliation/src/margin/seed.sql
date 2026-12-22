INSERT INTO src.project VALUES
 ('WP-2101', 'County aerial lidar survey',     'Geospatial',     'D. Okafor',    420000, 300000, 0.55),
 ('WP-2102', 'Bridge condition inspections',   'Infrastructure', 'L. Marsh',     260000, 200000, 0.50),
 ('WP-2103', 'Water utility GIS migration',    'Geospatial',     'P. Anand',     310000, 220000, 0.45),
 ('WP-2104', 'Transit center design',          'Architecture',   'R. Castillo',  780000, 560000, 0.40),
 ('WP-2105', 'Airfield pavement assessment',   'Infrastructure', 'J. Novak',     190000, 135000, 0.70),
 ('WP-2106', 'Campus master plan',             'Architecture',   'S. Lindqvist', 240000, 175000, 0.60);

CREATE TEMP TABLE plan (code text, hours numeric, rate numeric, expense numeric, invoice numeric) ON COMMIT DROP;
INSERT INTO plan VALUES ('WP-2101', 600, 85, 6000, 76000), ('WP-2102', 500, 95, 9500, 44000),
    ('WP-2103', 350, 90, 2500, 47000), ('WP-2104', 800, 100, 7000, 104000),
    ('WP-2105', 340, 88, 3200, 44000), ('WP-2106', 360, 92, 1800, 46000);

INSERT INTO src.timesheet
SELECT format('TS-%s-%s', to_char(m, 'YYMM'), p.code), p.code, (ARRAY['A. Reyes','B. Cho','C. Haddad','E. Walsh'])[w],
       m::date + (w - 1) * 7 + 2, p.hours / 4, p.rate
  FROM plan p, generate_series(date '2026-09-01', date '2026-11-01', interval '1 month') m, generate_series(1, 4) w;

INSERT INTO src.expense (project_code, expense_date, amount)
SELECT p.code, m::date + d, p.expense / 2
  FROM plan p, generate_series(date '2026-09-01', date '2026-11-01', interval '1 month') m, unnest(ARRAY[5, 19]) d
 ORDER BY m, p.code, d;

INSERT INTO src.invoice
SELECT format('INV-%s-%s', to_char(m, 'YYMM'), right(p.code, 4)), p.code, m::date + 27, p.invoice
  FROM plan p, generate_series(date '2026-09-01', date '2026-11-01', interval '1 month') m;

INSERT INTO src.general_ledger (period, category, project_code, amount, source, memo)
SELECT month_key, category, project_code, sum(amount), 'subledger', 'Posted from ' || category
  FROM src.lines GROUP BY month_key, category, project_code ORDER BY 1, 2, 3;

-- Three planted faults.
INSERT INTO src.general_ledger (period, category, project_code, amount, source, memo)
VALUES (date '2026-11-01', 'revenue', 'WP-2103', 18500, 'manual', 'Nov accrual, unbilled GIS milestone');
INSERT INTO src.timesheet
SELECT batch_id || '-R', project_code, employee, work_date, hours, cost_rate
  FROM src.timesheet WHERE batch_id = 'TS-2611-WP-2102';
UPDATE src.expense SET project_code = 'WP-2I04'
 WHERE project_code = 'WP-2104' AND date_trunc('month', expense_date) = date '2026-10-01';

CALL model.refresh_model();
