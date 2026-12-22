-- Load the scan batches the worker writes to S3 as newline-delimited JSON. Safe to run twice:
-- COPY skips files it has loaded, and MERGE keys on scan_id.
CREATE TABLE IF NOT EXISTS scans (
  scan_id STRING PRIMARY KEY, community STRING, room NUMBER, captured_at TIMESTAMP_NTZ,
  specific_gravity NUMBER(4,3), blood_index NUMBER(4,2), turbidity NUMBER(4,2), image_key STRING, firmware STRING);

CREATE TEMPORARY TABLE scans_stage LIKE scans;

COPY INTO scans_stage FROM @scan_batches
  FILE_FORMAT = (TYPE = JSON) MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE ON_ERROR = ABORT_STATEMENT;

MERGE INTO scans t
USING (SELECT * FROM scans_stage QUALIFY ROW_NUMBER() OVER (PARTITION BY scan_id ORDER BY captured_at) = 1) s
ON t.scan_id = s.scan_id
WHEN NOT MATCHED THEN INSERT VALUES
  (s.scan_id, s.community, s.room, s.captured_at, s.specific_gravity, s.blood_index, s.turbidity, s.image_key, s.firmware);
