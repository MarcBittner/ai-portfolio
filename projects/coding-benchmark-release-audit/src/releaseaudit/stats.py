"""May the release say that one agent is better than another?"""
from itertools import product

LEVEL = 0.05


def claim(rates: dict[str, list[float]]) -> dict:
    """Exact paired sign-flip test on the pass rates per task of the two best agents.

    Runs of one agent on one task are not independent, so the task is the unit, not the run.
    """
    first, second = sorted(rates, key=lambda a: (-sum(rates[a]), a))[:2]
    diffs = [a - b for a, b in zip(rates[first], rates[second], strict=True)]
    lead = sum(diffs)
    flips = [abs(sum(s * d for s, d in zip(signs, diffs, strict=True))) for signs in product((1, -1), repeat=len(diffs))]
    p = sum(f >= abs(lead) - 1e-9 for f in flips) / len(flips)
    points = round(100 * lead / len(diffs)) if diffs else 0
    differ = sum(abs(d) > 1e-9 for d in diffs)
    head = f"{first} is {points} points ahead of {second}"
    if p < LEVEL:
        text = f"{head} (p = {p:.3g}). The release may say that {first} leads."
    else:
        text = (f"{head}, but they differ on only {differ} of {len(diffs)} tasks (p = {p:.3g}). "
                "The release must call it a tie. At least 6 tasks that all favour one agent are needed to claim a lead.")
    return {"first": first, "second": second, "points": points, "p": p, "tie": p >= LEVEL, "text": text}
