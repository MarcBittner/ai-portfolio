"""The decision rules: plain functions over plain dicts, so they can be tested and read on their own."""

DEFAULTS = {
    "min_years": 2,
    "serious_window_months": 36,
    "lookback_months": 36,
    "speeding_points": 12,
    "crash_points": 25,
    "max_gap_months": 3,
    "clear_score": 80,
    "review_score": 55,
}
LIMITS = {
    "min_years": (0, 10),
    "serious_window_months": (0, 84),
    "lookback_months": (6, 84),
    "speeding_points": (0, 50),
    "crash_points": (0, 80),
    "max_gap_months": (0, 24),
    "clear_score": (0, 100),
    "review_score": (0, 100),
}
ORDER = {"clear": 0, "review": 1, "decline": 2}


def _label(kind):
    return kind.replace("_", " ")


def decide(a, r):
    stops, points = [], []
    if a["licence_class"] != "A":
        stops.append(f"Licence class {a['licence_class']}, class A needed")
    if a["years_licensed"] < r["min_years"]:
        stops.append(f"Licensed {a['years_licensed']} years, minimum {r['min_years']}")
    if a["failed_drug_test"]:
        stops.append("Failed drug test on file")
    for kind, ago in a["events"]:
        if kind == "serious_violation":
            if ago <= r["serious_window_months"]:
                stops.append(f"Serious violation {ago} months ago, window {r['serious_window_months']}")
            continue
        if ago > r["lookback_months"]:
            continue
        base = r["crash_points"] if kind == "preventable_crash" else r["speeding_points"]
        # Full weight for a year, half after that.
        cost = base if ago <= 12 else (base + 1) // 2
        if cost:
            points.append({"what": f"{_label(kind).capitalize()}, {ago} months ago", "points": cost})
    jobs = a["jobs"]
    for (_, ended), (started, _) in zip(jobs, jobs[1:], strict=False):
        gap = ended - started
        if gap > r["max_gap_months"] and started <= r["lookback_months"]:
            points.append({"what": f"Unexplained gap of {gap} months", "points": 10})
    recent = sum(1 for started, _ in jobs if started <= 36)
    if recent >= 4:
        points.append({"what": f"{recent} employers started in 3 years", "points": 15})
    score = max(0, 100 - sum(p["points"] for p in points))
    if stops or score < r["review_score"]:
        outcome = "decline"
    elif score < r["clear_score"]:
        outcome = "review"
    else:
        outcome = "clear"
    return {"ref": a["ref"], "outcome": outcome, "score": score, "stops": stops, "points": points}


def rank(people, r):
    out = [decide(a, r) for a in people]
    return sorted(out, key=lambda d: (ORDER[d["outcome"]], -d["score"], d["ref"]))


def compare(people, r, base=DEFAULTS):
    was = {a["ref"]: decide(a, base)["outcome"] for a in people}
    queue = rank(people, r)
    for d in queue:
        d["was"] = was[d["ref"]]
    counts = {k: sum(1 for d in queue if d["outcome"] == k) for k in ORDER}
    return {"counts": counts, "moved": sum(1 for d in queue if d["was"] != d["outcome"]), "queue": queue}
