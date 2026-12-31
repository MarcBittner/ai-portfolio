"""Count what stands still between each two steps, in people and in money."""

NAMES = (
    "First call → signed up",
    "Signed up → paperwork complete",
    "Paperwork complete → shipped",
    "Shipped → ordered again",
)


def stake(order) -> int:
    """Money not earned: the shipments up to the second one that did not happen."""
    return order.value * (2 if order.stopped_at < 3 else 1)


def steps(orders) -> list:
    out = [{"step": i, "name": name, "people": 0, "money": 0} for i, name in enumerate(NAMES)]
    for order in orders:
        if order.stopped_at is not None:
            out[order.stopped_at]["people"] += 1
            out[order.stopped_at]["money"] += stake(order)
    return out
