-- One definition per number. Dashboards and reports read these views and nothing below them.
-- as_of_day limits a metric to the days loaded by then, which is how the last published figure is rebuilt.
CREATE OR REPLACE MACRO metric_daily_attendance(as_of_day) AS TABLE
SELECT round(100.0 * p.n / (e.n * as_of_day), 2) AS value
FROM (SELECT count(*) AS n FROM stg_attendance JOIN calendar USING (school_date)
      WHERE is_present AND day_no <= as_of_day) p,
     (SELECT count(*) AS n FROM student) e;

CREATE OR REPLACE MACRO chronic_students(as_of_day) AS TABLE
SELECT student_id, any_value(school_id) AS school_id
FROM stg_attendance JOIN calendar USING (school_date) WHERE day_no <= as_of_day
GROUP BY student_id
HAVING count(*) FILTER (WHERE NOT is_present) >= 0.1 * max(as_of_day);

CREATE OR REPLACE MACRO metric_chronic_absence(as_of_day) AS TABLE
SELECT count(*) AS value FROM chronic_students(as_of_day);

CREATE OR REPLACE MACRO metric_present_latest_day(as_of_day) AS TABLE
SELECT count(*) AS value FROM stg_attendance JOIN calendar USING (school_date)
WHERE day_no = as_of_day AND is_present;
