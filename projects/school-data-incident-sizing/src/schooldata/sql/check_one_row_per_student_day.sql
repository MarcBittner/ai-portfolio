SELECT student_id, school_id, school_date, count(*) AS copies, string_agg(file_name, ', ' ORDER BY file_seq) AS files
FROM landing_attendance
GROUP BY student_id, school_id, school_date
HAVING count(*) > 1
ORDER BY school_date, student_id
