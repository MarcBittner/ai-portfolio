"""The one rule both methods are held to. Nothing here knows which method it is judging."""

FALSE_NAME_RATE = 0.01


def verdict(answer: dict, own: int, bar: float) -> str:
    """'right', 'wrong' or 'none' (no score over the bar, so no tune is named)."""
    if answer["score"] <= bar:
        return "none"
    return "right" if answer["named"] == own else "wrong"


def bar_from_checks(best_wrong_scores: list[float], rate: float = FALSE_NAME_RATE) -> float:
    """The score a wrong tune beats in `rate` of the checking cases."""
    if not best_wrong_scores:
        raise ValueError("no checking cases")
    ordered = sorted(best_wrong_scores, reverse=True)
    return ordered[int(len(ordered) * rate)]


def grid(clips: list[dict], method: str, bar: float) -> dict[tuple[int, int], tuple[int, int]]:
    """(speed, key) -> (tunes recognised, tunes tried)."""
    cells: dict[tuple[int, int], tuple[int, int]] = {}
    for clip in clips:
        cell = (clip["speed"], clip["key"])
        right, tried = cells.get(cell, (0, 0))
        hit = verdict(clip[method], clip["piece"], bar) == "right"
        cells[cell] = (right + hit, tried + 1)
    return cells
