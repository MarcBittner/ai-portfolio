DELETE FROM landing_attendance
WHERE rowid IN (
  SELECT rowid FROM landing_attendance
  QUALIFY row_number() OVER (PARTITION BY student_id, school_date ORDER BY file_seq DESC) > 1);
