"""Made-up agency: four clients, two ad channels, 14 days."""

import datetime as dt

CLIENTS = ["Bramble Bikes", "Cobalt Dental", "Juniper Outfitters", "Larkspur Foods"]
CHANNELS = ["search", "social"]
LAST_DAY = dt.date(2026, 3, 14)
DAYS = [(LAST_DAY - dt.timedelta(days=13 - i)).isoformat() for i in range(14)]

SCHEMA = """
CREATE TABLE raw_spend(day TEXT, client TEXT, channel TEXT, campaign_id INT, spend_cents INT);
CREATE TABLE raw_conversions(day TEXT, client TEXT, channel TEXT, conversions INT);
CREATE TABLE campaigns(campaign_id INT, client TEXT, channel TEXT, name TEXT);
CREATE TABLE campaign_labels(campaign_id INT, label TEXT);
"""


def rows(feed_late=False):
    spend, conversions, campaigns, labels = [], [], [], []
    campaign = 0
    for c, client in enumerate(CLIENTS):
        for h, channel in enumerate(CHANNELS):
            ids = []
            for name in ("brand", "prospecting"):
                campaign += 1
                ids.append(campaign)
                campaigns.append((campaign, client, channel, f"{channel} {name}"))
                labels.append((campaign, "evergreen"))
            labels.append((ids[1], "spring-test"))
            for d, day in enumerate(DAYS):
                if feed_late and day == DAYS[-1] and channel == "social":
                    continue
                for k, cid in enumerate(ids):
                    spend.append((day, client, channel, cid, 4_000 + 1_700 * c + 900 * h + 350 * k + (d * 137 + c * 59) % 800))
                # Some days record no conversion at all, so no row arrives.
                if (d + 3 * c + h) % 6:
                    conversions.append((day, client, channel, 3 + (d * 7 + c * 3 + h) % 9))
    return spend, conversions, campaigns, labels


LIVE_SQL = """WITH spend AS (
  SELECT day, client, channel, SUM(spend_cents) AS spend_cents
  FROM raw_spend GROUP BY day, client, channel
), conv AS (
  SELECT day, client, channel, SUM(conversions) AS conversions
  FROM raw_conversions GROUP BY day, client, channel
)
SELECT s.day, s.client, s.channel, s.spend_cents,
       COALESCE(c.conversions, 0) AS conversions
FROM spend s
LEFT JOIN conv c USING (day, client, channel)"""

_LABELS = """WITH spend AS (
  SELECT r.day, r.client, r.channel, SUM(r.spend_cents) AS spend_cents,
         GROUP_CONCAT(DISTINCT l.label) AS labels
  FROM raw_spend r
  JOIN campaign_labels l USING (campaign_id)
  GROUP BY r.day, r.client, r.channel
), conv AS (
  SELECT day, client, channel, SUM(conversions) AS conversions
  FROM raw_conversions GROUP BY day, client, channel
)
SELECT s.day, s.client, s.channel, s.spend_cents,
       COALESCE(c.conversions, 0) AS conversions, s.labels
FROM spend s
LEFT JOIN conv c USING (day, client, channel)"""

_LABELS_FIXED = """WITH tags AS (
  SELECT campaign_id, GROUP_CONCAT(label) AS labels
  FROM campaign_labels GROUP BY campaign_id
), spend AS (
  SELECT r.day, r.client, r.channel, SUM(r.spend_cents) AS spend_cents,
         GROUP_CONCAT(DISTINCT t.labels) AS labels
  FROM raw_spend r
  LEFT JOIN tags t USING (campaign_id)
  GROUP BY r.day, r.client, r.channel
), conv AS (
  SELECT day, client, channel, SUM(conversions) AS conversions
  FROM raw_conversions GROUP BY day, client, channel
)
SELECT s.day, s.client, s.channel, s.spend_cents,
       COALESCE(c.conversions, 0) AS conversions, s.labels
FROM spend s
LEFT JOIN conv c USING (day, client, channel)"""

_COST = LIVE_SQL.replace(
    "COALESCE(c.conversions, 0) AS conversions",
    "COALESCE(c.conversions, 0) AS conversions,\n       ROUND(s.spend_cents * 1.0 / NULLIF(c.conversions, 0)) AS cost_per_conversion_cents",
)

PROPOSALS = [
    {"id": "labels", "title": "Show campaign labels",
     "ask": "Account lead: \"Can the dashboard show which campaigns are tests?\"",
     "note": "Joined campaign_labels and listed the labels per day.",
     "sql": _LABELS, "fix_sql": _LABELS_FIXED},
    {"id": "faster", "title": "Speed up the load",
     "ask": "Client: \"The dashboard is slow in the morning.\"",
     "note": "Changed LEFT JOIN to JOIN so fewer rows are kept.",
     "sql": LIVE_SQL.replace("LEFT JOIN", "JOIN"), "fix_sql": LIVE_SQL},
    {"id": "tidy", "title": "Tidy the column names",
     "ask": "Analyst: \"Money columns should be in dollars.\"",
     "note": "Converted spend to dollars and renamed the column to spend.",
     "sql": LIVE_SQL.replace("s.spend_cents,", "s.spend_cents / 100.0 AS spend,"),
     "fix_sql": LIVE_SQL.replace("s.spend_cents,", "s.spend_cents, s.spend_cents / 100.0 AS spend,")},
    {"id": "cost", "title": "Add cost per conversion",
     "ask": "Strategist: \"We need cost per conversion on every line.\"",
     "note": "Added one computed column. Days without a conversion stay empty.",
     "sql": _COST, "fix_sql": None},
]
