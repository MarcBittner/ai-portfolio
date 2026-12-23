SELECT s.store_id, s.business_date, s.net_sales, s.tickets
FROM silver s
LEFT JOIN accepted a ON a.store_id = s.store_id AND a.business_date = s.business_date
WHERE a.store_id IS NULL
UNION ALL
SELECT store_id, business_date, net_sales, tickets FROM accepted
