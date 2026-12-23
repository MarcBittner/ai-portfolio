INSERT INTO landing_attendance
SELECT student_id, school_id, school_date, code, 'resent_by_school', 2
FROM sis_attendance a
WHERE school_id IN (10, 11)
  AND NOT EXISTS (SELECT 1 FROM landing_attendance l
                  WHERE l.student_id = a.student_id AND l.school_date = a.school_date);
