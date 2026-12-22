MERGE INTO fact_media_delivery AS t
USING stg_delivery AS s
ON t.delivery_date = s.delivery_date
  AND t.supplier = s.supplier
  AND t.client = s.client
  AND t.campaign = s.campaign
  AND t.placement = s.placement
WHEN MATCHED THEN UPDATE SET impressions = s.impressions, clicks = s.clicks, spend = s.spend
WHEN NOT MATCHED THEN INSERT (delivery_date, supplier, client, campaign, placement, impressions, clicks, spend)
VALUES (s.delivery_date, s.supplier, s.client, s.campaign, s.placement, s.impressions, s.clicks, s.spend);
