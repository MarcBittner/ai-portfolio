"""Delivery commitments, forecasts and measures over invented squad history."""

from __future__ import annotations

import random
from datetime import date, timedelta

TODAY = date(2027, 1, 4)
RUNS = 2000
CONFIDENCE = 0.85

SQUADS = {
    "Outreach": [7, 5, 8, 4, 6, 7, 3, 8],
    "Care access": [4, 5, 3, 6, 4, 2, 5, 4],
    "Platform": [6, 6, 5, 7, 4, 6, 7, 5],
}
OWNERS = ["Priya Raman", "Marcus Bell", "Dana Ortiz", "Lee Chen"]

# id, client, what was promised, squad, owner, open work items, due
COMMITMENTS = [
    ("C-1", "Cedar Valley Health Plan", "Refill reminders with pharmacist handoff", "Outreach", "Priya Raman", 19, date(2027, 2, 1)),
    ("C-2", "Cedar Valley Health Plan", "Quality measure export for screening gaps", "Platform", "Lee Chen", 11, date(2027, 1, 22)),
    ("C-3", "Harbor Community Health", "Spanish language ride booking", "Care access", "Dana Ortiz", 23, date(2027, 1, 29)),
    ("C-4", "Harbor Community Health", "Eligibility feed from the claims system", "Platform", None, 17, date(2027, 2, 5)),
    ("C-5", "Prairie Mutual", "Screening appointment booking", "Care access", "Marcus Bell", 14, date(2027, 2, 26)),
    ("C-6", "Prairie Mutual", "Consent sync for text messages", "Outreach", None, 8, date(2027, 1, 18)),
]

# change: (week, days from first commit to production, caused a failure, hours to restore)
CHANGES = [
    (w, d, f, h)
    for w, d, f, h in [
        (1, 9, True, 11), (1, 7, False, 0), (1, 12, False, 0), (2, 8, True, 9), (2, 10, False, 0), (3, 11, False, 0), (3, 6, True, 14), (3, 9, False, 0),
        (4, 8, False, 0), (4, 13, True, 7), (5, 7, False, 0), (5, 9, False, 0), (5, 6, True, 5), (6, 8, False, 0), (6, 7, False, 0),
        (7, 6, False, 0), (7, 5, True, 4), (7, 4, False, 0), (7, 6, False, 0), (8, 5, False, 0), (8, 3, False, 0), (8, 4, False, 0), (9, 5, False, 0),
        (9, 3, True, 2), (9, 4, False, 0), (9, 2, False, 0), (10, 4, False, 0), (10, 3, False, 0), (10, 5, False, 0), (11, 3, False, 0), (11, 2, False, 0),
        (11, 4, True, 3), (11, 3, False, 0), (12, 2, False, 0), (12, 3, False, 0), (12, 4, False, 0), (12, 2, False, 0),
    ]
]


def _median(values: list[float]) -> float:
    s = sorted(values)
    n = len(s)
    if not n:
        return 0.0
    return float(s[n // 2]) if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def measures(first_week: int, last_week: int) -> dict:
    rows = [c for c in CHANGES if first_week <= c[0] <= last_week]
    failed = [c for c in rows if c[2]]
    weeks = last_week - first_week + 1
    return {
        "releases_per_week": round(len(rows) / weeks, 1),
        "lead_time_days": _median([c[1] for c in rows]),
        "change_failure_pct": round(100 * len(failed) / len(rows)) if rows else 0,
        "restore_hours": _median([c[3] for c in failed]),
    }


def weeks_needed(history: list[int], items: int, seed: str) -> int:
    """Weeks within which CONFIDENCE of replayed futures finish, sampling past weekly throughput."""
    if items <= 0:
        return 0
    rng = random.Random(seed)
    results = []
    for _ in range(RUNS):
        left, weeks = items, 0
        while left > 0 and weeks < 52:
            left -= rng.choice(history)
            weeks += 1
        results.append(weeks)
    results.sort()
    return results[int(RUNS * CONFIDENCE) - 1]


def board(owners: dict[str, str], deferred: dict[str, int]) -> dict:
    """Forecast every commitment; a squad works its commitments in due date order."""
    out = []
    queued: dict[str, int] = {}
    for cid, client, what, squad, owner, items, due in sorted(COMMITMENTS, key=lambda c: c[6]):
        owner = owners.get(cid) if owners.get(cid) in OWNERS else owner
        cut = max(0, min(deferred.get(cid, 0), items - 1))
        open_items = items - cut
        queued[squad] = queued.get(squad, 0) + open_items
        forecast = TODAY + timedelta(weeks=weeks_needed(SQUADS[squad], queued[squad], f"{squad}:{queued[squad]}"))
        late = (forecast - due).days
        status = "no owner" if not owner else "late" if late > 0 else "on track"
        out.append({"id": cid, "client": client, "what": what, "squad": squad, "owner": owner, "items": open_items, "deferred": cut,
                    "due": due.isoformat(), "forecast": forecast.isoformat(), "days_late": max(0, late), "status": status})
    return {
        "today": TODAY.isoformat(),
        "confidence_pct": int(CONFIDENCE * 100),
        "owners": OWNERS,
        "commitments": out,
        "measures": {"before": measures(1, 6), "recent": measures(7, 12)},
    }
