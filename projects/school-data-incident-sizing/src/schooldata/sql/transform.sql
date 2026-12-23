-- A code nobody has mapped counts as not present. That default is what the accepted-codes check guards.
CREATE OR REPLACE VIEW stg_attendance AS
SELECT l.student_id, l.school_id, l.school_date, l.code, l.file_name,
       coalesce(m.counts_present, false) AS is_present
FROM landing_attendance l LEFT JOIN code_map m USING (code);
