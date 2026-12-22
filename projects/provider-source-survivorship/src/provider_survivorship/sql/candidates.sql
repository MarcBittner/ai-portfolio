-- Every value a source has asserted for a field, as known on each load day, ranked by the survivorship rules.
WITH days AS (SELECT DISTINCT load_day FROM bronze WHERE load_day <= {as_of}),
latest AS (
    SELECT d.load_day AS as_of, b.npi, b.field, b.source, b.value, b.observed_day, b.load_day, b.file_name, b.row_num,
           ROW_NUMBER() OVER (PARTITION BY d.load_day, b.npi, b.field, b.source ORDER BY b.load_day DESC, b.row_num DESC) AS recency
    FROM days d JOIN bronze b ON b.load_day <= d.load_day
    WHERE b.value <> '' AND b.file_name NOT IN (SELECT file_name FROM quarantine)
),
judged AS (
    SELECT l.as_of, l.npi, l.field, l.source, l.value, l.observed_day, l.load_day, l.file_name, l.row_num,
           r.priority, r.max_age_days,
           CASE WHEN l.as_of - l.observed_day > r.max_age_days THEN 1 ELSE 0 END AS stale
    FROM latest l JOIN rules r ON r.field = l.field AND r.source = l.source
    WHERE l.recency = 1
)
SELECT as_of, npi, field, source, value, observed_day, load_day, file_name, row_num, priority, max_age_days, stale,
       ROW_NUMBER() OVER (PARTITION BY as_of, npi, field ORDER BY stale, priority, observed_day DESC) AS place
FROM judged
