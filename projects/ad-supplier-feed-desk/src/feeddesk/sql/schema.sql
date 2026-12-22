CREATE TABLE fact_media_delivery (
  delivery_date DATE NOT NULL,
  supplier STRING NOT NULL,
  client STRING NOT NULL,
  campaign STRING NOT NULL,
  placement STRING NOT NULL,
  impressions INT64,
  clicks INT64,
  spend NUMERIC(14, 2)
)
PARTITION BY delivery_date
CLUSTER BY supplier, client;
