"""What is really on the shelf, day by day."""
from datetime import date

from .world import World


def count(world: World, item: str, depot: str, start: date, end: date, without: str = "") -> dict:
    """Units free on every day from start to end, with the day that has the fewest and who has the gear then.

    `without` leaves one order's own gear out of the count."""
    rows = [b for b in world.bookings
            if b.item == item and b.depot == depot and b.who != without and b.start <= end and b.end >= start]
    # The count only rises on a day when a booking begins, so those days are enough.
    worst, fullest, holders = 0, start, []
    for day in sorted({start} | {b.start for b in rows if b.start > start}):
        out: dict[str, list[int]] = {}
        for b in rows:
            if b.start <= day <= b.end:
                out.setdefault(b.who, [0, 0])[bool(b.hold)] += b.qty
        # A hold replaces the firm booking of the same order, so the two are not added up.
        total = sum(max(pair) for pair in out.values())
        if total > worst:
            worst, fullest, holders = total, day, [[who, max(pair)] for who, pair in out.items()]
    owns = world.stock[item].get(depot, 0)
    return {"owns": owns, "day": str(fullest), "out": holders, "left": max(0, owns - worst)}


def free(world: World, item: str, depot: str, start: date, end: date, without: str = "") -> int:
    return count(world, item, depot, start, end, without)["left"]
