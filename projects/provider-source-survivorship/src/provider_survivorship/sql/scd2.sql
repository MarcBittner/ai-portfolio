-- SCD Type 2: a new version starts only when the winning value or its source changes.
WITH winners AS (SELECT as_of, npi, field, value, source FROM candidates WHERE place = 1),
marked AS (
    SELECT as_of, npi, field, value, source,
           CASE WHEN LAG(value) OVER w = value AND LAG(source) OVER w = source THEN 0 ELSE 1 END AS changed
    FROM winners
    WINDOW w AS (PARTITION BY npi, field ORDER BY as_of)
),
starts AS (SELECT npi, field, value, source, as_of AS valid_from FROM marked WHERE changed = 1)
SELECT npi, field, value, source, valid_from,
       LEAD(valid_from) OVER (PARTITION BY npi, field ORDER BY valid_from) AS valid_to
FROM starts
