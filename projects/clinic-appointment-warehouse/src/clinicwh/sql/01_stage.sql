-- Every source lands as text, then is typed and coded here. A value that cannot be read becomes NULL.
CREATE TABLE stg AS
SELECT
  source,
  file_seq,
  row_no,
  nullif(trim(patient_id), '') AS patient_id,
  provider,
  CAST(try_strptime(birth_date, ['%m/%d/%Y', '%Y-%m-%d', '%d-%b-%Y']) AS DATE) AS birth_date,
  try_strptime(appt_at, ['%m/%d/%Y %H:%M', '%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S', '%d-%b-%Y %H:%M']) AS appt_at,
  try_strptime(booked_at, ['%m/%d/%Y %H:%M', '%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S', '%d-%b-%Y %H:%M']) AS booked_at,
  s.code AS status,
  a.code AS arm,
  l.status AS status_text
FROM landed l
LEFT JOIN status_codes s ON s.word = upper(trim(l.status))
LEFT JOIN arm_codes a ON a.word = upper(trim(l.reminder_arm));
