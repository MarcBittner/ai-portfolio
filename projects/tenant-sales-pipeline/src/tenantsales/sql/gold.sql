WITH month_to_date AS (
  SELECT store_id, sum(net_sales) AS sales, count(*) AS days
  FROM silver WHERE business_date BETWEEN '{month_start}' AND '{business_date}' GROUP BY store_id
),
today AS (
  SELECT store_id, net_sales FROM silver WHERE business_date = '{business_date}'
),
store_rent AS (
  SELECT s.mall_id, s.store_id, t.net_sales AS day_sales, COALESCE(m.days, 0) AS days,
    greatest(s.base_rent * {days} / 31.0, s.rent_pct * COALESCE(m.sales, 0)) AS rent
  FROM stores s
  LEFT JOIN month_to_date m ON m.store_id = s.store_id
  LEFT JOIN today t ON t.store_id = s.store_id
),
visitors AS (
  SELECT mall_id, sum(visitors) AS visitors FROM footfall GROUP BY mall_id
)
SELECT ml.mall_id, ml.name, ml.country, ml.currency,
  count(*) AS stores,
  count(r.day_sales) AS reported,
  COALESCE(sum(r.day_sales), 0) AS day_sales,
  COALESCE(sum(r.day_sales), 0) / ml.per_usd AS day_sales_usd,
  max(v.visitors) AS visitors,
  sum(CASE WHEN r.days = {days} THEN r.rent ELSE 0 END) AS rent_ready,
  sum(CASE WHEN r.days = {days} THEN 0 ELSE 1 END) AS not_billable
FROM store_rent r
JOIN malls ml ON ml.mall_id = r.mall_id
LEFT JOIN visitors v ON v.mall_id = ml.mall_id
GROUP BY ml.mall_id, ml.name, ml.country, ml.currency, ml.per_usd
ORDER BY ml.mall_id
