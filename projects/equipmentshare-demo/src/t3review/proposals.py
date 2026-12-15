"""Hand-made wrong answers a manager might bring to the review; each must be rejected."""

from __future__ import annotations

from t3review import metrics, seed


def bad_for(team_id: str) -> list[dict]:
    m = metrics.measure(seed.HISTORY[team_id])
    good = metrics.deterministic(m)
    if good is None:
        return [{"id": "pick-anyway", "title": "Picks a stage although none stands out", "proposal": {"bottleneck": "ci", "targets": {"cycle_time_hours": round(m["cycle_time_hours"] * 0.8, 1), "prs_per_week": round(m["prs_per_week"] * 1.2, 1)}}}]
    t = good["targets"]
    other = "review_wait" if good["bottleneck"] != "review_wait" else "ci"
    return [
        {"id": "blames-coding", "title": "Blames the engineers' coding speed", "proposal": {**good, "bottleneck": "coding"}},
        {"id": "wrong-stage", "title": "Names a stage the pull requests do not show", "proposal": {**good, "bottleneck": other}},
        {"id": "too-small", "title": "Calls a 5% gain a win", "proposal": {**good, "targets": {**t, "cycle_time_hours": round(m["cycle_time_hours"] * 0.95, 1)}}},
        {"id": "one-metric", "title": "Commits to only one number", "proposal": {**good, "targets": {"cycle_time_hours": t["cycle_time_hours"]}}},
        {"id": "overpromise", "title": "Promises five times the throughput", "proposal": {**good, "targets": {"cycle_time_hours": t["cycle_time_hours"], "prs_per_week": round(m["prs_per_week"] * 5, 1)}}},
        {"id": "vanity-metric", "title": "Swaps in lines of code", "proposal": {**good, "targets": {"cycle_time_hours": t["cycle_time_hours"], "lines_of_code": 9000}}},
    ]
