"""Invented suppliers and their delivery files. Deterministic, so a reset always gives the same morning."""

import csv
import io
import random
from datetime import date, timedelta

RUN_DATE = date(2026, 3, 16)
HISTORY_DAYS = 13
CLIENTS = ["Northwind Pet Supply", "Harbor Credit Union", "Juniper Outdoor"]
COLUMNS = ["delivery_date", "client", "campaign", "placement", "impressions", "clicks", "spend"]

SUPPLIERS = {
    "paid_search": {"name": "Paid search", "due": "06:00", "arrived": "05:12", "fault": None,
                    "placements": ["Brand terms", "Generic terms", "Competitor terms"], "cpm": 24.0},
    "paid_social": {"name": "Paid social", "due": "06:00", "arrived": "05:40", "fault": "cents",
                    "placements": ["Feed", "Stories", "Reels"], "cpm": 9.0},
    "programmatic": {"name": "Programmatic display", "due": "07:00", "arrived": "06:31", "fault": "duplicates",
                     "placements": ["Open exchange", "Private deal", "Native"], "cpm": 4.5},
    "retail_media": {"name": "Retail media", "due": "07:00", "arrived": "06:48", "fault": "renamed",
                     "placements": ["Sponsored product", "Onsite display"], "cpm": 12.0},
    "connected_tv": {"name": "Connected TV", "due": "07:30", "arrived": None, "fault": "late",
                     "placements": ["Streaming spot", "Pause screen"], "cpm": 31.0},
    "crm_email": {"name": "CRM email", "due": "06:30", "arrived": "04:55", "fault": "messy",
                  "placements": ["Weekly offer", "Win back"], "cpm": 2.0},
}


def rows_for(supplier: str, day: date) -> list[dict]:
    spec = SUPPLIERS[supplier]
    rng = random.Random(f"{supplier}:{day.isoformat()}")
    out = []
    for client in CLIENTS:
        for campaign in ("SPRING-LAUNCH", "ALWAYS-ON"):
            for placement in spec["placements"]:
                impressions = rng.randint(4_000, 30_000)
                clicks = int(impressions * rng.uniform(0.004, 0.03))
                spend = round(impressions / 1000 * spec["cpm"] * rng.uniform(0.85, 1.15), 2)
                out.append({"delivery_date": day.isoformat(), "client": client, "campaign": campaign,
                            "placement": placement, "impressions": str(impressions), "clicks": str(clicks),
                            "spend": f"{spend:.2f}"})
    return out


def history() -> list[tuple]:
    out = []
    for back in range(HISTORY_DAYS, 0, -1):
        day = RUN_DATE - timedelta(days=back)
        for supplier in SUPPLIERS:
            for r in rows_for(supplier, day):
                out.append((day, supplier, r["client"], r["campaign"], r["placement"], int(r["impressions"]),
                            int(r["clicks"]), r["spend"]))
    return out


def delivery(supplier: str) -> tuple[str, dict]:
    """Today's file as the supplier sent it, and the control totals from its manifest."""
    rows = rows_for(supplier, RUN_DATE)
    manifest = {"rows": len(rows), "spend": f"{sum(float(r['spend']) for r in rows):.2f}"}
    fault = SUPPLIERS[supplier]["fault"]
    columns = COLUMNS
    if fault == "cents":
        for r in rows:
            r["spend"] = str(round(float(r["spend"]) * 100))
    elif fault == "duplicates":
        rows = rows + [dict(r) for r in rows[:6]]
    elif fault == "renamed":
        columns = [c if c != "spend" else "media_cost" for c in COLUMNS]
        for r in rows:
            r["media_cost"] = r.pop("spend")
    elif fault == "messy":
        for i, r in enumerate(rows):
            if i % 3 == 0:
                r["campaign"] = f" {r['campaign'].lower()} "
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue(), manifest
