WITH daily AS (
  SELECT delivery_date, SUM(spend) AS spend
  FROM fact_media_delivery
  WHERE supplier = '{supplier}' AND delivery_date < CAST('{run_date}' AS DATE)
  GROUP BY delivery_date
), usual AS (
  SELECT AVG(spend) AS usual_spend FROM daily
), today AS (
  SELECT SUM(spend) AS file_spend FROM stg_delivery
)
SELECT
  ROUND(today.file_spend, 2) AS spend_in_file,
  ROUND(usual.usual_spend, 2) AS usual_daily_spend,
  ROUND(today.file_spend / usual.usual_spend, 1) AS times_usual
FROM today CROSS JOIN usual
WHERE today.file_spend / usual.usual_spend > 3 OR today.file_spend / usual.usual_spend < 0.33;
