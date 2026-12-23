SELECT s.student_id, s.school_id, c.school_date
FROM student s CROSS JOIN calendar c
ANTI JOIN landing_attendance l ON l.student_id = s.student_id AND l.school_date = c.school_date
ORDER BY c.school_date, s.student_id
