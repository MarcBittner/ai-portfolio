"""Invented sample data. `invoice_usd` is the total the ad platform billed, the number a customer dashboard must match."""

D1, D2 = "2026-03-02", "2026-03-03"


def _rows(campaigns, key, values, **extra):
    return [{"campaign_id": c, "date": d, key: v, **extra} for (c, d), v in zip([(c, d) for c in campaigns for d in (D1, D2)], values, strict=True)]


CHANGES = [
    {
        "id": "CH-101", "connector": "Google Ads", "summary": "Convert cost_micros to dollars", "agent_usd": 0.62,
        "rows": _rows(["g-brand", "g-search"], "cost_micros", [1_250_000_000, 1_310_000_000, 2_400_000_000, 2_180_000_000]),
        "invoice_usd": 7140.0,
        "tests": [([{"campaign_id": "g1", "date": D1, "cost_micros": 5_000_000}], 5.0)],
    },
    {
        "id": "CH-102", "connector": "Meta Ads", "summary": "Remove duplicate rows from retried API pages", "agent_usd": 0.88,
        "rows": _rows(["m-retarget", "m-prospect"], "spend", [900.0, 1100.0, 3200.0, 2950.0]) + [{"campaign_id": "m-retarget", "date": D1, "spend": 900.0}],
        "invoice_usd": 8150.0,
        "tests": [([{"campaign_id": "m1", "date": D1, "spend": 10.0}] * 2, 10.0)],
    },
    {
        "id": "CH-103", "connector": "LinkedIn Ads", "summary": "Load EU accounts into the spend table", "agent_usd": 0.71,
        "rows": _rows(["l-abm-us"], "cost", [1800.0, 1750.0], currency="USD") + _rows(["l-abm-eu"], "cost", [2000.0, 2100.0], currency="EUR"),
        "invoice_usd": 7978.0,
        "tests": [([{"campaign_id": "l1", "date": D1, "cost": 42.0, "currency": "USD"}], 42.0)],
    },
    {
        "id": "CH-104", "connector": "TikTok Ads", "summary": "Move to the v2 reporting endpoint", "agent_usd": 0.54,
        "rows": _rows(["t-video"], "spend", [640.0, 702.0]),
        "invoice_usd": 1342.0,
        "tests": [([{"campaign_id": "t1", "date": D1, "spend": 7.0}], 7.0)],
    },
    {
        "id": "CH-105", "connector": "HubSpot", "summary": "Add debug logging to the campaign cost sync", "agent_usd": 0.33,
        "rows": _rows(["h-nurture"], "cost", [120.0, 135.0], owner_email="dana@example.com"),
        "invoice_usd": 255.0,
        "tests": [([{"campaign_id": "h1", "date": D1, "cost": 3.0, "owner_email": "a@example.com"}], 3.0)],
    },
    {
        "id": "CH-106", "connector": "Salesforce", "summary": "Show campaign names next to cost", "agent_usd": 0.47,
        "rows": _rows(["s-web", "s-event", "s-partner"], "actual_cost", [300.0, 280.0, 1500.0, 0.0, 410.0, 395.0]),
        "invoice_usd": 2885.0,
        "tests": [([{"campaign_id": "s1", "date": D1, "actual_cost": 9.0}], 9.0)],
    },
    {
        "id": "CH-107", "connector": "Google Analytics", "summary": "Roll hourly ad cost up to days", "agent_usd": 0.95,
        "rows": [{"campaign_id": "ga-cpc", "hour_utc": h, "ad_cost": c} for h, c in [("2026-03-02T18:00:00", 400.0), ("2026-03-03T03:00:00", 650.0), ("2026-03-03T19:00:00", 500.0)]],
        "invoice_usd": 1550.0, "daily_usd": {D1: 1050.0, D2: 500.0},
        "tests": [([{"campaign_id": "a1", "hour_utc": "2026-03-02T12:00:00", "ad_cost": 4.0}], 4.0)],
    },
    {
        "id": "CH-108", "connector": "Microsoft Ads", "summary": "Add campaign names with one batch lookup", "agent_usd": 0.41,
        "rows": _rows(["b-brand", "b-generic"], "spend", [210.0, 198.0, 560.0, 601.0]),
        "invoice_usd": 1569.0,
        "tests": [([{"campaign_id": "b1", "date": D1, "spend": 2.0}], 2.0)],
    },
    {
        "id": "CH-109", "connector": "Amazon Ads", "summary": "Add cost per click to the spend feed", "agent_usd": 0.58,
        "rows": _rows(["z-sponsored"], "cost", [820.0, 790.0], clicks=400),
        "invoice_usd": 1610.0,
        "tests": [([{"campaign_id": "z1", "date": D1, "cost": 6.0, "clicks": 3}], 6.0), ([{"campaign_id": "z1", "date": D2, "cost": 0.0, "clicks": 0}], 0.0)],
    },
]
BY_ID = {c["id"]: c for c in CHANGES}
