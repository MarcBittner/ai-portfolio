"""Compares the decisions with the right answers. Only this and the label maker know them."""

from math import comb


def _at_most(misses: int, trials: int, rate: float) -> float:
    return sum(comb(trials, i) * rate**i * (1 - rate) ** (trials - i) for i in range(misses + 1))


def upper_bound(misses: int, trials: int, confidence: float = 0.95) -> float:
    """The largest true miss rate still compatible with what was seen (exact binomial, one-sided)."""
    if misses >= trials:
        return 1.0
    low, high = misses / trials, 1.0
    for _ in range(60):
        middle = (low + high) / 2
        if _at_most(misses, trials, middle) > 1 - confidence:
            low = middle
        else:
            high = middle
    return high


def one_in(rate: float) -> int:
    """'Up to 1 in N', rounded so that the sentence never claims more than the figure."""
    return max(1, int(1 / rate))


def tally(decisions: dict[str, str], answers: dict[str, dict]) -> dict:
    bad = [i for i, a in answers.items() if a["bad"]]
    good = [i for i, a in answers.items() if not a["bad"]]
    missed = [i for i in bad if decisions[i] == "pass"]
    stopped = [i for i in good if decisions[i] == "person"]
    kinds: dict[str, dict] = {}
    for label, answer in answers.items():
        row = kinds.setdefault(answer["kind"], {"bad": answer["bad"], "of": 0, "passed": 0, "person": 0})
        row["of"] += 1
        row["passed" if decisions[label] == "pass" else "person"] += 1
    bound = upper_bound(len(missed), len(bad))
    return {"bad": len(bad), "good": len(good), "bad_passed": len(missed), "good_stopped": len(stopped),
            "bound": bound, "one_in": one_in(bound), "kinds": kinds}
