-- One reason per rejected row: the first rule it breaks.
CREATE TABLE checked AS
SELECT *,
  CASE
    WHEN patient_id IS NULL THEN 'No patient identifier'
    WHEN appt_at IS NULL THEN 'Appointment time cannot be read'
    WHEN booked_at IS NULL THEN 'Booking time cannot be read'
    WHEN booked_at > appt_at THEN 'Booked after the appointment'
    WHEN birth_date IS NULL THEN 'Birth date cannot be read'
    WHEN birth_date > DATE '2026-06-01' THEN 'Birth date in the future'
    WHEN status IS NULL THEN 'Outcome code not recognised'
    WHEN arm IS NULL THEN 'Reminder code not recognised'
  END AS problem
FROM stg;

-- The same visit sent twice: the newest file wins, so reloading a file changes nothing.
CREATE TABLE ranked AS
SELECT *, row_number() OVER (
    PARTITION BY source, patient_id, appt_at ORDER BY file_seq DESC, row_no DESC) AS version
FROM checked
WHERE problem IS NULL;
