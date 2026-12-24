CREATE OR REPLACE TABLE gold.dim_site AS
SELECT DENSE_RANK() OVER (ORDER BY site) AS site_key, site FROM (SELECT DISTINCT site FROM silver.ticket);

CREATE OR REPLACE TABLE gold.dim_date AS
SELECT business_date, STRFTIME(business_date, '%Y-%m') AS month, DAYNAME(business_date) AS weekday
FROM (SELECT business_date FROM silver.ticket UNION SELECT business_date FROM silver.pos_sale);

-- grain: one row per site per day
CREATE OR REPLACE TABLE gold.fact_admission AS
SELECT s.site_key, t.business_date, SUM(t.guests) AS attendance, SUM(t.amount) AS admission_revenue
FROM silver.ticket t JOIN gold.dim_site s USING (site)
GROUP BY s.site_key, t.business_date;

-- grain: one row per site per day per category
CREATE OR REPLACE TABLE gold.fact_sale AS
SELECT s.site_key, p.business_date, p.category, SUM(p.amount) AS revenue
FROM silver.pos_sale p JOIN gold.dim_site s USING (site)
GROUP BY s.site_key, p.business_date, p.category;
