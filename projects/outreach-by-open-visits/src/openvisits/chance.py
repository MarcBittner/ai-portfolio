"""How many homeowners will say yes to a text, and how likely it is that this is more than the open visits."""
from collections import Counter
from math import exp, lgamma


def _log_beta(a: float, b: float) -> float:
    return lgamma(a) + lgamma(b) - lgamma(a + b)


def yes_chances(n: int, texts: int, yes: int, upto: int) -> list[float]:
    """Chance of 0, 1 .. upto yes from n texts, after `yes` of `texts` earlier ones.

    The true share is not known. Every share is taken as equally likely before the first text, so a short
    history gives a wide spread and with it a smaller wave (beta-binomial, uniform prior).
    """
    a, b = yes + 1, texts - yes + 1
    return [exp(lgamma(n + 1) - lgamma(k + 1) - lgamma(n - k + 1) + _log_beta(k + a, n - k + b) - _log_beta(a, b)) if k <= n else 0.0
            for k in range(upto + 1)]


def expected(texts: int, yes: int) -> float:
    return (yes + 1) / (texts + 2)


def outcome(groups: Counter, known: dict, visits: int) -> dict:
    """groups: how many texts for each reason. known: reason -> (texts, yes) so far."""
    total = [1.0] + [0.0] * visits
    mean = 0.0
    for reason, n in groups.items():
        texts, yes = known.get(reason, (0, 0))
        part = yes_chances(n, texts, yes, visits)
        total = [sum(total[i] * part[k - i] for i in range(k + 1)) for k in range(visits + 1)]
        mean += n * expected(texts, yes)
    short = sum((visits - k) * p for k, p in enumerate(total))
    return {"too_many": max(0.0, 1 - sum(total)), "yes": mean, "turned_away": max(0.0, mean - visits + short), "empty": short}


def largest_wave(reasons: list[str], known: dict, visits: int, limit: float) -> int:
    """The longest start of the ranked list whose chance of too many yes stays within the limit."""
    if visits <= 0:
        return 0
    low, high = 0, len(reasons)
    while low < high:
        middle = (low + high + 1) // 2
        if outcome(Counter(reasons[:middle]), known, visits)["too_many"] <= limit + 1e-12:
            low = middle
        else:
            high = middle - 1
    return low
