WITH usual AS (
  SELECT store_id, median(net_sales) AS usual_sales FROM silver WHERE business_date < '{business_date}' GROUP BY store_id
),
numbered AS (
  SELECT i.*, row_number() OVER (PARTITION BY i.store_id, i.business_date ORDER BY i.line) AS copy FROM incoming i
)
SELECT n.line, n.country, n.store_id, n.business_date, n.currency, n.net_sales, n.tickets,
  CASE
    WHEN s.store_id IS NULL THEN 'store is not in the lease register'
    WHEN n.currency <> s.currency THEN 'currency does not match the store country'
    WHEN n.net_sales IS NULL OR n.net_sales < 0 THEN 'sales are negative or empty'
    WHEN n.copy > 1 THEN 'second report for the same store and day'
    WHEN n.net_sales > {max_times} * u.usual_sales THEN 'over {max_times} times the usual day for this store'
    ELSE 'ok'
  END AS reason
FROM numbered n
LEFT JOIN stores s ON s.store_id = n.store_id
LEFT JOIN usual u ON u.store_id = n.store_id
ORDER BY n.line
