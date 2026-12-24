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
    percent = {a: round(100 * sum(rates[a]) / len(diffs)) if diffs else 0 for a in (first, second)}
    points = percent[first] - percent[second]
    better, worse = sum(d > 1e-9 for d in diffs), sum(d < -1e-9 for d in diffs)
    head = f"{first} is {points} points ahead of {second}" if lead > 1e-9 else f"{first} and {second} have the same score"
    if p < LEVEL:
        text = f"{head} (p = {p:.3g}). The release may say that {first} leads."
    else:
        text = (f"{head}. {first} does better on {better} of {len(diffs)} scored tasks, {second} on {worse}. "
                f"That is too little to prove a lead (p = {p:.3g}), so the release must call it a tie. "
                "A lead needs at least 6 tasks on which the same agent does better.")
    return {"first": first, "second": second, "points": points, "p": p, "tie": p >= LEVEL, "text": text}
