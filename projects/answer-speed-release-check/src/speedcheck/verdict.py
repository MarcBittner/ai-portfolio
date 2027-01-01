"""Right answers before and after, how sure 40 questions can be, and the release rule."""

from math import sqrt

Z95 = 1.959964
ALLOWED_LOSS = 4


def compare(before: list[bool], after: list[bool]) -> dict:
    """95% range for a paired difference: Agresti and Min (2005), half a count added to each of the four cells."""
    n = len(before)
    lost = sum(b and not a for b, a in zip(before, after))
    gained = sum(a and not b for b, a in zip(before, after))
    middle = (gained - lost) / (n + 2)
    spread = Z95 * sqrt(lost + gained + 1 - (gained - lost) ** 2 / (n + 2)) / (n + 2)
    low, high = n * max(-1.0, middle - spread), n * min(1.0, middle + spread)
    seen = "worse" if high < 0 else "better" if low > 0 else "no difference can be seen"
    return {"difference": gained - lost, "lost": lost, "gained": gained, "low": round(low, 1),
            "high": round(high, 1), "seen": seen}


def decide(low: float, new_invented: int, faster: bool) -> dict:
    """Release only a faster change whose range rules out losing more than ALLOWED_LOSS right answers."""
    reasons = []
    if new_invented:
        many = "1 answer now states" if new_invented == 1 else f"{new_invented} answers now state"
        reasons.append(f"{many} a figure the code cannot find in the filing")
    if low < -ALLOWED_LOSS:
        reasons.append(f"40 questions cannot rule out losing more than {ALLOWED_LOSS} right answers")
    if not faster:
        reasons.append("the typical answer is not faster")
    if reasons:
        return {"release": False, "reason": "; ".join(reasons)}
    return {"release": True, "reason": f"it is faster, and losing more than {ALLOWED_LOSS} right answers is ruled out"}
