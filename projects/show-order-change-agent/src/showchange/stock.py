"""What is really on the shelf, day by day."""
from datetime import date

from .world import World


def free(world: World, item: str, depot: str, start: date, end: date, without: str = "") -> int:
    """Units free on every day from start to end. `without` leaves one order's own gear out of the count."""
    rows = [b for b in world.bookings
            if b.item == item and b.depot == depot and b.who != without and b.start <= end and b.end >= start]
    # The count only rises on a day when a booking begins, so those days are enough.
    worst = 0
    for day in {start} | {b.start for b in rows if b.start > start}:
        out: dict[str, list[int]] = {}
        for b in rows:
            if b.start <= day <= b.end:
                out.setdefault(b.who, [0, 0])[bool(b.hold)] += b.qty
        # A hold replaces the firm booking of the same order, so the two are not added up.
        worst = max(worst, sum(max(pair) for pair in out.values()))
    return max(0, world.stock[item].get(depot, 0) - worst)
