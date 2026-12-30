"""One new day arrives. It is published into the daily mart only if every check passes."""
import datetime as dt

from scandesk.warehouse import LAST, Warehouse

DAY = LAST + dt.timedelta(days=1)
BATCHES = {
    "clean": "A clean day",
    "twice": "The events file was delivered twice",
    "no_campaign": "The tracker dropped campaign ids",
    "cents": "The ad network sent spend in cents",
    "cut": "The events file arrived half written",
}


def _batch(kind: str) -> tuple[str, str]:
    """SQL for the arriving events and spend: a recent day re-dated, with one fault."""
    campaign = "CASE WHEN event_id % 9 = 0 THEN NULL ELSE campaign_id END" if kind == "no_campaign" else "campaign_id"
    events = f"SELECT event_id + 100000000 AS event_id, DATE '{DAY}' AS dt, event, {campaign} AS campaign_id, revenue_usd FROM app_events WHERE dt = DATE '{LAST}'"
    if kind == "cut":
        events += " AND event_id % 2 = 0"
    if kind == "twice":
        events = f"{events} UNION ALL {events}"
    amount = "spend_usd * 100" if kind == "cents" else "spend_usd"
    spend = f"SELECT DATE '{DAY}' AS dt, campaign_id, {amount} AS spend_usd FROM ad_spend WHERE dt = DATE '{LAST}'"
    return events, spend


MART = """
, e AS (SELECT dt, campaign_id, count(*) FILTER (WHERE event = 'install') AS installs, sum(revenue_usd) AS revenue FROM events GROUP BY 1, 2),
     j AS (SELECT s.dt, c.network, sum(s.spend_usd) AS spend, sum(e.installs) AS installs, sum(e.revenue) AS revenue
           FROM spend s JOIN e USING (dt, campaign_id) JOIN campaigns c USING (campaign_id) GROUP BY 1, 2)
SELECT dt, network, round(spend, 2) AS spend_usd, installs::BIGINT AS installs, round(spend / installs, 2) AS usd_per_install, round(revenue, 2) AS revenue_usd
FROM j
"""


def run(warehouse: Warehouse, kind: str) -> dict:
    if kind not in BATCHES:
        raise ValueError("Unknown batch.")
    events, spend = _batch(kind)
    head = f"WITH events AS ({events}), spend AS ({spend})"
    week = f"dt > DATE '{LAST - dt.timedelta(days=7)}'"

    def one(sql: str):
        return warehouse.run(f"{head} {sql}")[1][0]

    rows, ids = one("SELECT count(*), count(DISTINCT event_id) FROM events")
    missing = one("SELECT count(*) FROM events WHERE campaign_id IS NULL OR campaign_id NOT IN (SELECT campaign_id FROM campaigns)")[0]
    usual_rows = one(f"SELECT median(n) FROM (SELECT count(*) AS n FROM app_events WHERE {week} GROUP BY dt)")[0]
    total = one("SELECT sum(spend_usd) FROM spend")[0]
    usual_spend = one(f"SELECT median(v) FROM (SELECT sum(spend_usd) AS v FROM ad_spend WHERE {week} GROUP BY dt)")[0]
    checks = [
        {"check": "Each event arrives once", "passed": rows == ids, "seen": f"{rows - ids} repeated ids"},
        {"check": "Every event has a known campaign", "passed": missing == 0, "seen": f"{missing} without one"},
        {"check": "Row count is within 30% of a usual day", "passed": 0.7 * usual_rows <= rows <= 1.3 * usual_rows, "seen": f"{rows:,} rows, usual {usual_rows:,.0f}"},
        {"check": "Spend is under 3 times a usual day", "passed": total <= 3 * usual_spend, "seen": f"${total:,.0f}, usual ${usual_spend:,.0f}"},
    ]
    published = all(c["passed"] for c in checks)
    last = f"WITH events AS (SELECT * FROM app_events WHERE dt = DATE '{LAST}'), spend AS (SELECT dt, campaign_id, spend_usd FROM ad_spend WHERE dt = DATE '{LAST}')"
    columns, mart = warehouse.run(f"{last} {MART} ORDER BY network")
    if published:
        mart += warehouse.run(head + MART + " ORDER BY network")[1]
    return {"day": str(DAY), "published": published, "checks": checks, "columns": columns, "mart": [[f"{v:.2f}" if isinstance(v, float) else str(v) for v in r] for r in mart]}
