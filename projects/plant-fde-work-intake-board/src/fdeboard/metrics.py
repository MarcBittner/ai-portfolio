from __future__ import annotations

import math

from .data import SHIPPED

MIN_WEEKS = 4


def review(s: dict) -> dict:
    last = s["after"][-3:]
    realized = math.fsum(last) / len(last)
    asked = s["baseline"] - s["predicted"]
    got = s["baseline"] - realized
    share = got / asked if asked else 0.0
    if s["weeks"] < MIN_WEEKS:
        status, note = "too_early", f"Only {s['weeks']} weeks of data. No verdict before {MIN_WEEKS}."
    elif share >= 0.8:
        status, note = "on_track", "Delivered at least 80% of the predicted gain."
    elif share >= 0.5:
        status, note = "partial", "Between half and 80% of the predicted gain. Ask the site what is still manual."
    else:
        status, note = "missed", "Under half of the predicted gain. Reopen the work item and check the assumption behind the estimate."
    return {"id": s["id"], "title": s["title"], "metric": s["metric"], "baseline": s["baseline"], "predicted": s["predicted"],
            "realized": round(realized, 1), "share_of_predicted": round(share, 2), "weeks": s["weeks"], "status": status, "note": note}


def review_all() -> list[dict]:
    return [review(s) for s in SHIPPED]
