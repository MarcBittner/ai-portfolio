CREATE TABLE dim_site AS SELECT site_id, site_name, state, kw_dc, battery_kwh, in_service, _line FROM sites;

CREATE TABLE dim_contract AS SELECT contract_id, site_id, customer_name, rate_usd_kwh, start_date, _line FROM contracts;

CREATE TABLE fact_site_month AS
SELECT s.site_id, k.month, s.site_name, c.customer_name, m.kwh, i.kwh_billed, i.amount_usd,
       c.rate_usd_kwh, m._line AS meter_line, i._line AS invoice_line, i.invoice_id
FROM (SELECT site_id, month FROM meter
      UNION SELECT c.site_id, i.month FROM invoices i JOIN contracts c USING (contract_id)) k
JOIN dim_site s ON s.site_id = k.site_id
LEFT JOIN dim_contract c ON c.site_id = k.site_id
LEFT JOIN meter m ON m.site_id = k.site_id AND m.month = k.month
LEFT JOIN invoices i ON i.contract_id = c.contract_id AND i.month = k.month;
