DELETE FROM appointments;
DELETE FROM quarantine WHERE source = 'truck appointments';

WITH parsed AS (
  SELECT line, container_no, pickup_time, trucker, clean_no(container_no) AS no,
    CASE
      WHEN pickup_time ~ '^\d{4}-\d{2}-\d{2} ([01]\d|2[0-3]):[0-5]\d$'
        THEN to_timestamp(pickup_time, 'YYYY-MM-DD HH24:MI')
      WHEN pickup_time ~ '^\d{2}/\d{2}/\d{4} ([01]\d|2[0-3]):[0-5]\d$'
        THEN to_timestamp(pickup_time, 'MM/DD/YYYY HH24:MI')
      WHEN pickup_time ~* '^\d{2}-[a-z]{3}-\d{2} ([01]\d|2[0-3])[0-5]\d$'
        THEN to_timestamp(pickup_time, 'DD-MON-YY HH24MI')
    END::timestamp AS pickup_at
  FROM raw_appointments
), checked AS (
  SELECT *, CASE
      WHEN NOT valid_no(no) THEN 'check digit does not match the container number'
      WHEN pickup_at IS NULL THEN 'pickup time is not in a known format'
      WHEN NOT EXISTS (SELECT 1 FROM containers c WHERE c.no = parsed.no) THEN 'container is not in the yard inventory'
    END AS problem
  FROM parsed
), ranked AS (
  -- A rebooking arrives as a second row: the newest line wins.
  SELECT *, row_number() OVER (PARTITION BY no ORDER BY line DESC) AS age FROM checked WHERE problem IS NULL
), rejected AS (
  INSERT INTO quarantine (source, line, raw, reason)
  SELECT 'truck appointments', line, concat_ws(', ', container_no, pickup_time, trucker), problem
  FROM checked WHERE problem IS NOT NULL
  UNION ALL
  SELECT 'truck appointments', line, concat_ws(', ', container_no, pickup_time, trucker),
         'replaced by a later rebooking'
  FROM ranked WHERE age > 1
)
INSERT INTO appointments SELECT no, pickup_at, trucker FROM ranked WHERE age = 1;
