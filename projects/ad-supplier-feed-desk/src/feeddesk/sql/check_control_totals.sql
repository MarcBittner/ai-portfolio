SELECT
  COUNT(*) AS rows_in_file,
  {expected_rows} AS rows_on_manifest,
  ROUND(SUM(spend), 2) AS spend_in_file,
  CAST('{expected_spend}' AS NUMERIC) AS spend_on_manifest
FROM stg_delivery
HAVING COUNT(*) != {expected_rows} OR ABS(SUM(spend) - CAST('{expected_spend}' AS NUMERIC)) > 1;
