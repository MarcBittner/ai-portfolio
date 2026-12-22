DROP SCHEMA IF EXISTS desk CASCADE;
CREATE SCHEMA desk;

CREATE TABLE desk.engineer (name text PRIMARY KEY, hours_per_week int NOT NULL);
CREATE TABLE desk.campus (
    key text PRIMARY KEY, name text NOT NULL, module text NOT NULL, sis text NOT NULL,
    engineer text NOT NULL REFERENCES desk.engineer, go_live date NOT NULL, hours_left int NOT NULL,
    live boolean NOT NULL DEFAULT false, run_no int NOT NULL DEFAULT 0, result jsonb
);
CREATE TABLE desk.field_map (campus text REFERENCES desk.campus, field text, source_column text NOT NULL,
    PRIMARY KEY (campus, field));
CREATE TABLE desk.term_map (campus text REFERENCES desk.campus, source_code text, term text NOT NULL,
    PRIMARY KEY (campus, source_code));
CREATE TABLE desk.stage_student (campus text, line int, student_id text, first_name text, last_name text,
    email text, gpa text, reason text NOT NULL, PRIMARY KEY (campus, line));
CREATE TABLE desk.stage_enrollment (campus text, line int, student_id text, course_code text, term text,
    credit_hours text, reason text NOT NULL, PRIMARY KEY (campus, line));
CREATE TABLE desk.student (campus text, student_id text, first_name text, last_name text, email text, gpa numeric,
    PRIMARY KEY (campus, student_id));
CREATE TABLE desk.enrollment (campus text, student_id text, course_code text, term text, credit_hours int NOT NULL,
    PRIMARY KEY (campus, student_id, course_code, term),
    FOREIGN KEY (campus, student_id) REFERENCES desk.student);

-- Replace a campus's published rows from staging in one transaction and report what arrived where.
CREATE FUNCTION desk.publish(p_campus text)
RETURNS TABLE (dataset text, source bigint, published bigint, rejected bigint, published_hours bigint,
               rejected_hours bigint)
LANGUAGE plpgsql AS $$
BEGIN
    DELETE FROM desk.enrollment e WHERE e.campus = p_campus;
    DELETE FROM desk.student s WHERE s.campus = p_campus;
    INSERT INTO desk.student
        SELECT t.campus, t.student_id, t.first_name, t.last_name, t.email, NULLIF(t.gpa, '')::numeric
        FROM desk.stage_student t WHERE t.campus = p_campus AND t.reason = '';
    INSERT INTO desk.enrollment
        SELECT t.campus, t.student_id, t.course_code, t.term, t.credit_hours::int
        FROM desk.stage_enrollment t WHERE t.campus = p_campus AND t.reason = '';
    RETURN QUERY
    SELECT 'students', count(*), (SELECT count(*) FROM desk.student s WHERE s.campus = p_campus),
           count(*) FILTER (WHERE t.reason <> ''), 0::bigint, 0::bigint
    FROM desk.stage_student t WHERE t.campus = p_campus
    UNION ALL
    SELECT 'enrollments', count(*), (SELECT count(*) FROM desk.enrollment e WHERE e.campus = p_campus),
           count(*) FILTER (WHERE t.reason <> ''),
           (SELECT coalesce(sum(e.credit_hours), 0) FROM desk.enrollment e WHERE e.campus = p_campus),
           coalesce(sum(CASE WHEN t.credit_hours ~ '^\d+$' THEN t.credit_hours::int END)
                    FILTER (WHERE t.reason <> ''), 0)
    FROM desk.stage_enrollment t WHERE t.campus = p_campus;
END $$;
