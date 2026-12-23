-- The Delta extract job retried and delivered the last ten school days a second time.
INSERT INTO landing_attendance
SELECT a.student_id, a.school_id, a.school_date, a.code, 'delta_retry', 2
FROM sis_attendance a JOIN school s USING (school_id)
WHERE s.region = 'Delta' AND a.day_no > 10;
