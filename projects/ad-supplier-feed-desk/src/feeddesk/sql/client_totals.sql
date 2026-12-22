SELECT
  client,
  SUM(CASE WHEN delivery_date = CAST('{run_date}' AS DATE) THEN spend ELSE 0 END) AS spend_today,
  COUNT(DISTINCT CASE WHEN delivery_date = CAST('{run_date}' AS DATE) THEN supplier END) AS suppliers_today,
  SUM(spend) AS spend_14_days,
  SUM(clicks) AS clicks_14_days
FROM fact_media_delivery
GROUP BY client
ORDER BY client;
