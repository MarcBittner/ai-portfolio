"""The verdict for a plan and the one sentence that may go to it. Differences are members minus others."""

LIMIT = 0.1
LABELS = {"send": "Send it", "hold": "Hold it, the result is gone", "unalike": "Hold it, the groups are not alike",
          "early": "Too early to say"}


def verdict(low: float, high: float, claim: float, worst_gap: float) -> str:
    """send, hold or early. `claim` is the difference last quarter's report gave.

    A range that still holds last quarter's figure cannot tell it from nothing: too early. A range
    that holds no change but not that figure says the figure was wrong: hold.
    """
    if worst_gap > LIMIT:
        return "hold"
    if high < 0:
        return "send"
    if low > 0 or claim < low:
        return "hold"
    return "early"


def span(low: float, high: float) -> str:
    """A range of differences in words."""
    if high <= 0:
        return f"between {-high:.1f} and {-low:.1f} fewer"
    if low >= 0:
        return f"between {low:.1f} and {high:.1f} more"
    return f"between {-low:.1f} fewer and {high:.1f} more"


def figure(diff: float) -> str:
    return f"{abs(diff):.1f} {'fewer' if diff < 0 else 'more'}"
