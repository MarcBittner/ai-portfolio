"""How much a model's checked answers prove, kind by kind."""

import math

Z = 1.6448536  # one-sided, 95 percent
SHARE_DECIDED = 0.8


def upper_end(wrong: int, n: int) -> float:
    """Upper end of Wilson's range for the share of wrong verdicts, in 100."""
    if n == 0:
        return 100.0
    p, z2 = wrong / n, Z * Z
    middle = p + z2 / (2 * n)
    spread = Z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n))
    return 100 * (middle + spread) / (1 + z2 / n)


def tally(verdicts: list) -> dict:
    """`verdicts` is a list of (verdict, truly_same); a missing verdict counts as not decided."""
    decided = [(v, same) for v, same in verdicts if v in ("same", "different")]
    joined = sum(1 for v, same in decided if v == "same" and not same)
    missed = sum(1 for v, same in decided if v == "different" and same)
    return {
        "checked": len(verdicts), "decided": len(decided), "cannot_tell": len(verdicts) - len(decided),
        "joined": joined, "missed": missed, "wrong": joined + missed,
        "upper": round(upper_end(joined + missed, len(decided)), 1),
    }


def proven(entry: dict, bar: int) -> bool:
    if not entry or not entry["checked"] or entry["decided"] < SHARE_DECIDED * entry["checked"]:
        return False
    return upper_end(entry["wrong"], entry["decided"]) <= bar
