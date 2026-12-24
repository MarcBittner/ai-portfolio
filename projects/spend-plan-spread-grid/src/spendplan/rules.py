"""What a published plan may not do. web/src/check.js holds the same rules for the screen."""


def cumulative(offices: list[str], values: list[int]) -> dict[str, list[int]]:
    """Planned money per office from October to the end of each quarter."""
    out: dict[str, list[int]] = {}
    for line, office in enumerate(offices):
        totals = out.setdefault(office, [0, 0, 0, 0])
        for quarter in range(4):
            totals[quarter] += sum(values[line * 12 : line * 12 + quarter * 3 + 3])
    return out


def find_breaks(
    offices: list[str],
    closed: int,
    allotments: dict[str, list[int]],
    held: list[int],
    published: list[int],
    proposed: list[int],
) -> list[dict]:
    breaks = []
    for cell, amount in enumerate(proposed):
        line, month = divmod(cell, 12)
        if month < closed:
            if amount != published[cell]:
                moved = abs(amount - published[cell])
                breaks.append({"kind": "closed", "line": line, "month": month, "amount": moved})
        # A month already short in the published plan may be improved, or left alone.
        elif amount < held[cell] and amount < published[cell]:
            breaks.append({"kind": "held", "line": line, "month": month, "amount": held[cell] - amount})
    before, after = cumulative(offices, published), cumulative(offices, proposed)
    for office, limits in allotments.items():
        for quarter, limit in enumerate(limits):
            over = after.get(office, [0] * 4)[quarter] - limit
            # An allotment can be cut below a plan that is already out, so only a larger breach is refused.
            if over > 0 and over > before.get(office, [0] * 4)[quarter] - limit:
                breaks.append({"kind": "allotment", "office": office, "quarter": quarter, "amount": over})
    return breaks
