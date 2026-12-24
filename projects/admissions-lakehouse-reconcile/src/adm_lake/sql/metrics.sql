-- One definition of attendance, admissions revenue and per capita spending.
-- Per cap = in-venue sales (food, retail, photo) divided by guests admitted. Ticket money is not in it.
CREATE OR REPLACE VIEW gold.site_month AS
WITH admitted AS (
    SELECT f.site_key, d.month, SUM(f.attendance) AS attendance, SUM(f.admission_revenue) AS admission_revenue
    FROM gold.fact_admission f JOIN gold.dim_date d USING (business_date)
    GROUP BY f.site_key, d.month
), spent AS (
    SELECT f.site_key, d.month, SUM(f.revenue) AS in_venue_revenue
    FROM gold.fact_sale f JOIN gold.dim_date d USING (business_date)
    GROUP BY f.site_key, d.month
)
SELECT s.site, a.month, a.attendance, a.admission_revenue, COALESCE(p.in_venue_revenue, 0) AS in_venue_revenue,
       ROUND(COALESCE(p.in_venue_revenue, 0) / NULLIF(a.attendance, 0), 2) AS per_cap
FROM admitted a
JOIN gold.dim_site s USING (site_key)
LEFT JOIN spent p USING (site_key, month);
