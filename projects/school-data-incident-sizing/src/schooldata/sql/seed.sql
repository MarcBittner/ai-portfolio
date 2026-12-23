-- All rows are invented. Arithmetic instead of random() keeps every run identical.
CREATE TABLE school AS
SELECT i AS school_id,
       ['Cedar','Juniper','Harbor','Summit','Orchard','Prairie','Lantern','Meridian','Willow','Beacon','Foundry','Aspen'][i]
         || CASE WHEN i % 3 = 0 THEN ' High' WHEN i % 3 = 1 THEN ' Elementary' ELSE ' Middle' END AS name,
       ['North','Delta','Coast','Lakes'][(i - 1) // 3 + 1] AS region
FROM range(1, 13) t(i);

CREATE TABLE student AS
SELECT i AS student_id, (i - 1) % 12 + 1 AS school_id FROM range(1, 1801) t(i);

CREATE TABLE calendar AS
SELECT d::DATE AS school_date, row_number() OVER (ORDER BY d) AS day_no
FROM range(DATE '2026-11-02', DATE '2026-12-01', INTERVAL 1 DAY) t(d)
WHERE dayofweek(d) BETWEEN 1 AND 5
ORDER BY d LIMIT 20;

CREATE TABLE code_map (code VARCHAR PRIMARY KEY, meaning VARCHAR, counts_present BOOLEAN);
INSERT INTO code_map VALUES ('P', 'present', true), ('T', 'tardy', true),
                            ('A', 'absent', false), ('E', 'excused absence', false);

CREATE TABLE sis_attendance AS
SELECT s.student_id, s.school_id, c.school_date, c.day_no,
       CASE WHEN (s.student_id * 7) % 97 < 12 AND (s.student_id + c.day_no * 5) % 6 = 0 THEN 'A'
            WHEN (s.student_id * 13 + c.day_no * 7) % 31 = 0 THEN 'A'
            WHEN (s.student_id * 3 + c.day_no) % 67 = 0 THEN 'E'
            WHEN (s.student_id * 11 + c.day_no * 5) % 9 = 0 THEN 'T'
            ELSE 'P' END AS code
FROM student s CROSS JOIN calendar c;

CREATE TABLE landing_attendance AS
SELECT student_id, school_id, school_date, code, 'nightly' AS file_name, 1 AS file_seq FROM sis_attendance;
