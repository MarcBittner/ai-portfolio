"""Structured tool evaluation: hard gates first, then a weighted score, then enough evidence."""

CRITERIA = {"quality": "Task quality", "time": "Time saved", "cost": "Cost per task", "fit": "Works with any assistant"}
DEFAULT_WEIGHTS = {"quality": 40, "time": 25, "cost": 20, "fit": 15}
ADOPT_AT = 70
DROP_BELOW = 50
MIN_TASKS = 20


def decide(candidate, weights):
    total = sum(weights.values())
    score = round(sum(candidate["scores"][k] * w for k, w in weights.items()) / total) if total else 0
    failed = [g for g, ok in candidate["gates"].items() if not ok]
    if failed:
        return score, "Drop", "Fails a hard gate: " + ", ".join(failed) + ". No score can override it."
    if score < DROP_BELOW:
        return score, "Drop", f"Score {score} is below {DROP_BELOW}."
    if candidate["tasks"] < MIN_TASKS:
        return score, "Hold", f"Only {candidate['tasks']} trial tasks; {MIN_TASKS} are needed before adopting."
    if score < ADOPT_AT:
        return score, "Hold", f"Score {score} is below the {ADOPT_AT} needed to adopt."
    return score, "Adopt", f"Score {score} over {candidate['tasks']} trial tasks, all gates passed."
