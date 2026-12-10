"""One timeline per run: ids matched, lab clock moved to UTC, mg/dL converted to g/L."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta

from rundesk.feeds import LAB_UTC_OFFSET_H, Feeds

SAMPLE_ID = re.compile(r"^r-(\d{4}) / S\d{2}$")
BATCH_ID = re.compile(r"-R(\d{4})$")


def merge(run: int, feeds: Feeds) -> dict:
    points, quarantined = [], []
    start = None
    for r in feeds.controller:
        m = BATCH_ID.search(r["batch"])
        if not m or int(m.group(1)) != run:
            quarantined.append({**r, "reason": "batch id does not match this run"})
            continue
        t = datetime.strptime(r["ts_utc"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=UTC)
        start = start or t
        points.append({"row": r["row"], "source": "controller", "hour": round((t - start).total_seconds() / 3600, 1),
                       "temp": r["TEMP_PV"], "ph": r["PH_PV"], "do": r["DO_PV"], "agitation": r["AGIT_PV"]})
    for r in feeds.lab:
        m = SAMPLE_ID.match(r["sample_id"])
        if start is None or not m or int(m.group(1)) != run:
            quarantined.append({**r, "reason": "sample id cannot be matched to a run, so it is not used"})
            continue
        local = datetime.strptime(r["drawn_local"], "%m/%d/%Y %H:%M").replace(tzinfo=UTC)
        t = local - timedelta(hours=LAB_UTC_OFFSET_H)
        points.append({"row": r["row"], "source": "lab", "hour": round((t - start).total_seconds() / 3600, 1),
                       "glucose": round(r["Gluc (mg/dL)"] / 100, 2), "lactate": round(r["Lac (mg/dL)"] / 100, 2)})
    points.sort(key=lambda p: (p["hour"], p["row"]))
    return {"points": points, "quarantined": quarantined}
