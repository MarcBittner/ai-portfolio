INSERT INTO price_request
  (request_id, region, account, sku, quantity, discount_pct, reason, raised_by, raised_at, status)
SELECT
  (SELECT 'PR-' || CAST(COALESCE(MAX(CAST(SUBSTR(request_id, 4) AS INTEGER)), 1000) + 1 AS VARCHAR) FROM price_request),
  ?, ?, p.sku, ?, ?, ?, u.username, CAST(CURRENT_TIMESTAMP AS TIMESTAMP), 'open'
FROM product p
JOIN app_user u ON u.username = ? AND (u.region IS NULL OR u.region = ?)
WHERE p.sku = ?;
