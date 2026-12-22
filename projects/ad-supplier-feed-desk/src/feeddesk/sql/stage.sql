CREATE OR REPLACE TABLE stg_delivery AS
SELECT
  SAFE_CAST(delivery_date AS DATE) AS delivery_date,
  '{supplier}' AS supplier,
  TRIM(client) AS client,
  UPPER(TRIM(campaign)) AS campaign,
  TRIM(placement) AS placement,
  SAFE_CAST(impressions AS INT64) AS impressions,
  SAFE_CAST(clicks AS INT64) AS clicks,
  SAFE_CAST(spend AS NUMERIC) AS spend
FROM raw_delivery;
