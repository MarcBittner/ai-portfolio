SELECT l.student_id, l.school_id, l.school_date, l.code, l.file_name
FROM landing_attendance l ANTI JOIN code_map m USING (code)
ORDER BY l.school_date, l.student_id
