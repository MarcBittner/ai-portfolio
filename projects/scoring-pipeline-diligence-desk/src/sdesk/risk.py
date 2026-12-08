"""Risk register: impact from a fixed rubric, likelihood from how much of the feed is affected."""
from __future__ import annotations

IMPACT = {
    "crash": (5, "The scoring job dies and no creator gets a score", "Wrap per-creator scoring, quarantine the failing creator, alert on a failed run", 1),
    "bad_values": (4, "Missing or negative counts crash or silently skew scores", "Schema validation at ingest; reject and count bad rows", 1),
    "zero_followers": (4, "Division by zero on new accounts takes down the batch", "Guard denominators; fill or skip with a recorded reason", 1),
    "duplicates": (4, "Re-delivered rows inflate views and shift ranks (idempotency broken)", "Idempotent upsert on (creator, day)", 2),
    "unit_drift": (5, "A source changes units and scores for its creators collapse without any error", "Contract test per source; scale-change alarm", 2),
    "bot_spike": (4, "One manipulated creator compresses every other score under min-max scaling", "Outlier cap and a rank-based scale", 2),
    "stale_source": (3, "Creators whose feed stopped keep a confident score from old data", "Freshness check; show 'no data' instead of a rank", 2),
    "late_arrival": (3, "Late rows land out of order and position-based windows use the wrong days", "Sort by event date; window by date, not by position", 3),
}
LABEL = {
    "crash": "Batch crashes", "bad_values": "Bad values in the feed", "zero_followers": "Zero follower counts",
    "duplicates": "Duplicate deliveries", "unit_drift": "Unit drift in one source", "bot_spike": "Outlier / bot spike",
    "stale_source": "Stale source still ranked", "late_arrival": "Late, out-of-order rows",
}
PHASE = ((15, "Weeks 1-2: stabilise"), (9, "By day 30: harden"), (0, "By day 90: prevent"))


def likelihood(affected: int, total: int) -> int:
    share = affected / total if total else 0
    for floor, score in ((0.5, 5), (0.25, 4), (0.12, 3), (0.06, 2)):
        if share >= floor:
            return score
    return 1


def phase(score: int) -> str:
    return next(label for floor, label in PHASE if score >= floor)


def register(findings: list[dict], total_creators: int) -> list[dict]:
    rows = []
    for f in findings:
        impact, why, fix, _ = IMPACT[f["class"]]
        lk = likelihood(len(f["creators"]), total_creators)
        score = impact * lk
        rows.append({"class": f["class"], "title": LABEL[f["class"]], "affected": len(f["creators"]), "count": f["count"],
                     "detail": f["detail"], "impact": impact, "likelihood": lk, "risk": score,
                     "why": why, "fix": fix, "phase": phase(score)})
    rows.sort(key=lambda r: (-r["risk"], -r["impact"], IMPACT[r["class"]][3], r["class"]))
    for i, r in enumerate(rows, 1):
        r["id"] = f"F-{i}"
    return rows
