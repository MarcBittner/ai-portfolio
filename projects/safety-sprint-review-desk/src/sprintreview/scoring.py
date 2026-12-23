"""Calibration, bands, feedback and round comparison. Pure functions."""
from math import sqrt

CRITERIA = {
    "why": "Explains why it matters",
    "method": "Method is sound",
    "limits": "Honest about limits",
    "finish": "Finished enough to build on",
}
NEXT_STEPS = {
    "why": "Open with the failure this work helps catch and who would act on your result.",
    "method": "Add a baseline and a held-out set, and report both next to your headline number.",
    "limits": "State the sample size, what you did not test, and one result that would prove you wrong.",
    "finish": "Publish the code and a one-command rerun so someone else can start from where you stopped.",
}
STRONG, YES = 4.0, 3.2
DISAGREE = 1.25


def mean(values):
    values = list(values)
    return sum(values) / len(values)


def review_score(review):
    return mean(review["scores"].values())


def severities(reviews, sweeps=30):
    """Fit score = quality(submission) + severity(reviewer); severities average zero."""
    by_sub, by_rev = {}, {}
    for r in reviews:
        by_sub.setdefault(r["submission"], []).append(r)
        by_rev.setdefault(r["reviewer"], []).append(r)
    severity = dict.fromkeys(by_rev, 0.0)
    for _ in range(sweeps):
        quality = {s: mean(review_score(r) - severity[r["reviewer"]] for r in rs) for s, rs in by_sub.items()}
        severity = {v: mean(review_score(r) - quality[r["submission"]] for r in rs) for v, rs in by_rev.items()}
        centre = mean(severity.values())
        severity = {v: s - centre for v, s in severity.items()}
    return severity


def band(score):
    if score >= STRONG:
        return "Strong yes"
    return "Yes" if score >= YES else "Not yet"


def rate(reviews, severity):
    """Ratings for one submission's reviews."""
    raw = mean(review_score(r) for r in reviews)
    adjusted = [review_score(r) - severity[r["reviewer"]] for r in reviews]
    calibrated = min(5.0, max(1.0, mean(adjusted)))
    by_criterion = {
        key: min(5.0, max(1.0, mean(r["scores"][key] - severity[r["reviewer"]] for r in reviews))) for key in CRITERIA
    }
    spread = max(adjusted) - min(adjusted)
    return {
        "raw": round(raw, 2),
        "calibrated": round(calibrated, 2),
        "raw_band": band(round(raw, 2)),
        "band": band(round(calibrated, 2)),
        "criteria": {k: round(v, 2) for k, v in by_criterion.items()},
        "spread": round(spread, 2),
        "disagree": spread >= DISAGREE,
    }


def feedback(title, rating, notes):
    criteria = rating["criteria"]
    best = max(criteria, key=criteria.get)
    worst = min(criteria, key=criteria.get)
    lines = [
        f"Thank you for submitting “{title}”.",
        f"Rating: {rating['band']} ({rating['calibrated']:.1f} of 5, adjusted for how strictly each reviewer scores).",
        f"Strongest: {CRITERIA[best].lower()} ({criteria[best]:.1f}).",
        f"Work on next: {CRITERIA[worst].lower()} ({criteria[worst]:.1f}). {NEXT_STEPS[worst]}",
    ]
    lines += [f"Reviewer note: {n}" for n in notes if n]
    if rating["disagree"]:
        lines.insert(0, "HOLD: reviewers disagree. Get another review before sending.")
    return "\n".join(lines)


def proportion_change(before_hits, before_n, after_hits, after_n):
    """Difference in shares with a 95% interval (Agresti-Caffo)."""
    p1 = (before_hits + 1) / (before_n + 2)
    p2 = (after_hits + 1) / (after_n + 2)
    half = 1.96 * sqrt(p1 * (1 - p1) / (before_n + 2) + p2 * (1 - p2) / (after_n + 2))
    return _change(before_hits / before_n, after_hits / after_n, p2 - p1, half)


def mean_change(before, after):
    def var(xs):
        m = mean(xs)
        return sum((x - m) ** 2 for x in xs) / (len(xs) - 1)

    diff = mean(after) - mean(before)
    half = 1.96 * sqrt(var(before) / len(before) + var(after) / len(after))
    return _change(mean(before), mean(after), diff, half)


def _change(before, after, centre, half):
    low, high = centre - half, centre + half
    verdict = "Went up" if low > 0 else "Went down" if high < 0 else "Too close to call"
    return {"before": before, "after": after, "low": low, "high": high, "verdict": verdict}
