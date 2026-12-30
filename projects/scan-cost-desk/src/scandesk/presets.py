PRESETS = [
    {
        "id": "installs",
        "title": "Installs by country, last week of the data",
        "before": """SELECT country, count(*) AS installs
FROM (SELECT * FROM app_events) e
WHERE event = 'install'
  AND event_ts >= TIMESTAMP '2026-12-21 00:00:00'
GROUP BY country
ORDER BY country""",
        "after": """SELECT country, count(*) AS installs
FROM app_events
WHERE event = 'install'
  AND dt >= DATE '2026-12-21'
GROUP BY country
ORDER BY country""",
    },
    {
        "id": "cpi",
        "title": "Cost per install by network, December",
        "before": """SELECT c.network,
       round(sum(s.spend_usd) / count(*), 2) AS usd_per_install
FROM app_events e
JOIN ad_spend s ON s.campaign_id = e.campaign_id
JOIN campaigns c ON c.campaign_id = e.campaign_id
WHERE e.event = 'install'
  AND e.dt BETWEEN DATE '2026-12-01' AND DATE '2026-12-27'
  AND s.dt BETWEEN DATE '2026-12-01' AND DATE '2026-12-27'
GROUP BY c.network
ORDER BY c.network""",
        "after": """WITH installs AS (
  SELECT campaign_id, count(*) AS n FROM app_events
  WHERE event = 'install' AND dt BETWEEN DATE '2026-12-01' AND DATE '2026-12-27'
  GROUP BY campaign_id
), spend AS (
  SELECT campaign_id, sum(spend_usd) AS usd FROM ad_spend
  WHERE dt BETWEEN DATE '2026-12-01' AND DATE '2026-12-27'
  GROUP BY campaign_id
)
SELECT c.network, round(sum(spend.usd) / sum(installs.n), 2) AS usd_per_install
FROM installs
JOIN spend ON spend.campaign_id = installs.campaign_id
JOIN campaigns c ON c.campaign_id = installs.campaign_id
GROUP BY c.network
ORDER BY c.network""",
    },
    {
        "id": "revenue",
        "title": "Revenue by day, first half of December",
        "before": """SELECT CAST(event_ts AS DATE) AS day, round(sum(revenue_usd), 2) AS revenue
FROM app_events
WHERE CAST(event_ts AS DATE) BETWEEN DATE '2026-12-01' AND DATE '2026-12-15'
GROUP BY 1
ORDER BY 1""",
        "after": """SELECT dt AS day, round(sum(revenue_usd), 2) AS revenue
FROM app_events
WHERE dt BETWEEN DATE '2026-12-01' AND DATE '2026-12-15'
GROUP BY 1
ORDER BY 1""",
    },
]
