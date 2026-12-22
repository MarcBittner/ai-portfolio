WITH parsed AS (
  SELECT line, container_no, position, clean_no(container_no) AS no,
         regexp_match(clean_no(position), '^B([0-9]{2})([1-4])([1-4])$') AS p
  FROM raw_yard
), placed AS (
  SELECT *, p[1]::int AS bay, p[2]::int AS row_no, p[3]::int AS tier,
         count(*) OVER (PARTITION BY p) AS in_slot
  FROM parsed
), checked AS (
  SELECT *, CASE
      WHEN NOT valid_no(no) THEN 'check digit does not match the container number'
      WHEN p IS NULL THEN 'yard position is missing or unreadable'
      WHEN in_slot > 1 THEN 'two containers recorded in the same slot'
    END AS problem
  FROM placed
), rejected AS (
  INSERT INTO quarantine (source, line, raw, reason)
  SELECT 'yard inventory', line, concat_ws(', ', container_no, position), problem FROM checked WHERE problem IS NOT NULL
)
INSERT INTO containers
SELECT no, bay, row_no, tier, bay, row_no, tier FROM checked WHERE problem IS NULL;
