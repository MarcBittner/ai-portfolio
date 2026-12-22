SELECT delivery_date, client, campaign, placement, impressions, clicks, spend
FROM stg_delivery
WHERE delivery_date IS NULL OR impressions IS NULL OR clicks IS NULL OR spend IS NULL OR clicks > impressions OR spend < 0;
