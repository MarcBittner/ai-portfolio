SELECT client, campaign, placement, COUNT(*) AS copies, SUM(spend) AS spend
FROM stg_delivery
GROUP BY delivery_date, client, campaign, placement
HAVING COUNT(*) > 1
ORDER BY client, campaign, placement;
