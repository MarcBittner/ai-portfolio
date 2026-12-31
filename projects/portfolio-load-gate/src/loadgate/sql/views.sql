CREATE VIEW mart_finance AS
SELECT site_id, month, site_name, customer_name, kwh_billed, rate_usd_kwh, amount_usd, invoice_id FROM fact_site_month;

CREATE VIEW mart_operations AS
SELECT site_id, month, site_name, 'masked' AS customer_name, kwh FROM fact_site_month;

CREATE VIEW mart_asset AS
SELECT site_id, month, site_name, 'masked' AS customer_name, kwh, kwh_billed, amount_usd FROM fact_site_month;
