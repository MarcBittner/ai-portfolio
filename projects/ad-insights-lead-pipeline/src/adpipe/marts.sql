-- Lead funnel by ad set: spend and Meta leads from the ads fact, quality and value from the CRM.
WITH ads AS (
  SELECT campaign, adset, SUM(spend) AS spend, SUM(clicks) AS clicks,
         SUM(impressions) AS impressions, SUM(leads) AS leads
  FROM fact_ad_day GROUP BY campaign, adset
), crm AS (
  SELECT d.adset,
         COUNT(*) AS crm_leads,
         SUM(l.score >= 60) AS qualified,
         SUM(CASE WHEN l.score >= 60 THEN l.value ELSE 0 END) AS pipeline_value
  FROM crm_lead l
  JOIN fact_ad_day d ON d.ad_id = l.ad_id AND d.date = l.click_date
  JOIN dim_conversion c ON c.event_id = l.event_id
  GROUP BY d.adset
)
SELECT ads.campaign, ads.adset, ROUND(ads.spend, 2) AS spend, ads.leads,
       ROUND(100.0 * ads.clicks / NULLIF(ads.impressions, 0), 2) AS ctr_pct,
       ROUND(ads.spend / NULLIF(ads.clicks, 0), 2) AS cpc,
       ROUND(ads.spend / NULLIF(ads.leads, 0), 2) AS cpl,
       COALESCE(crm.qualified, 0) AS qualified,
       ROUND(ads.spend / NULLIF(crm.qualified, 0), 2) AS cost_per_qualified,
       ROUND(COALESCE(crm.pipeline_value, 0) / NULLIF(ads.spend, 0), 2) AS roas
FROM ads LEFT JOIN crm USING (adset)
ORDER BY cost_per_qualified
