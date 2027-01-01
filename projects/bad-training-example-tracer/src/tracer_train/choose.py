"""Two rules written down before the runs they judge."""


def proposed_number(right_on_choosing: dict[int, int], slack: int = 5) -> int:
    """The number to leave out: most right answers on the choosing set, and the smaller number
    when two are within `slack` requests of each other."""
    best = max(right_on_choosing.values())
    return min(k for k, right in right_on_choosing.items() if right >= best - slack)


def is_gain(before: list[int], after: list[int]) -> bool:
    """A change counts only when the middle values differ by more than the seeds spread on either side."""
    middle = lambda values: sorted(values)[len(values) // 2]
    spread = max(max(before) - min(before), max(after) - min(after))
    return abs(middle(after) - middle(before)) > spread
