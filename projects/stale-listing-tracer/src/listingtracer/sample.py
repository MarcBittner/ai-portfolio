"""One invented hour of listing traffic. The faults come from delays and failures, run through the real handlers."""
import random
from datetime import UTC, datetime
from functools import lru_cache

from .log import Line
from .pipeline import Delivery, Schedule, replay

START = int(datetime(2026, 3, 12, 8, tzinfo=UTC).timestamp() * 1000)
HOUR = 3_600_000
STREETS = ("Alder Court", "Birch Lane", "Cedar Rise", "Dogwood Drive", "Elm Terrace", "Fern Hollow", "Garnet Way",
           "Hazel Street", "Iris Close", "Juniper Road", "Kestrel Row", "Larch Avenue", "Maple Bend", "Nettle Path",
           "Orchard View", "Poplar Place", "Quarry Road", "Rowan Street", "Sorrel Lane", "Thistle Hill", "Umber Way",
           "Violet Court", "Willow Walk", "Yarrow Street", "Aspen Loop", "Bramble Lane", "Clover Close", "Damson Road",
           "Elder Way", "Foxglove Drive")


class Builder:
    def __init__(self):
        self.random = random.Random(41)
        self.s = Schedule(end=START + HOUR)
        self.home, self.ver, self.price, self.messages = "", 0, 0, 0

    def start(self, n: int, street: str) -> None:
        r = self.random
        self.home, self.ver, self.price = f"H-{1001 + n * 7}", r.randint(3, 6), r.randrange(285, 940, 5) * 1000
        self.s.known.append(Line(START + n * 3, "store.checkpoint", self.home, self.ver, "for_sale", self.price,
                                 address=f"{r.randint(12, 980)} {street}"))

    def publish(self, at_s: float, status: str = "for_sale", cut: int = 0, lag_s: float | None = None,
                arrives: bool = True, same_version: bool = False, **faults) -> None:
        r = self.random
        self.ver += not same_version
        self.price -= cut
        t = START + round(at_s * 1000)
        if not same_version:
            self.s.known.append(Line(t, "feed.published", self.home, self.ver, status, self.price))
        if not arrives:
            return
        self.messages += 1
        lag = r.randint(1800, 8200) if lag_s is None else round(lag_s * 1000)
        line = Line(t + lag, "feed.received", self.home, self.ver, status, self.price, f"m-{self.messages:03d}")
        timing = {"store_ms": r.randint(40, 120), "index_ms": r.randint(300, 900), "evict_ms": r.randint(20, 60)}
        self.s.deliveries.append(Delivery(line, **{**timing, **faults}))

    def views(self, count: int, from_s: float = 5) -> None:
        for _ in range(count):
            t = START + self.random.randint(round(from_s * 1000), HOUR - 2000)
            self.s.views.append((t, self.home, self.random.randint(30, 90)))

    def view(self, at_s: float, ms: int) -> None:
        self.s.views.append((START + round(at_s * 1000), self.home, ms))


def build() -> Schedule:
    b = Builder()
    streets = iter(enumerate(STREETS))

    def home(views: int = 12, from_s: float = 5) -> Builder:
        b.start(*next(streets))
        b.views(views, from_s)
        return b

    # Two updates close together; the older one is delayed and lands last in the store.
    for at, status, count in ((640, "pending", 26), (1310, "for_sale", 14), (2105, "sold", 17)):
        h = home(count)
        h.publish(at, cut=10_000, lag_s=214)
        h.publish(at + 75, status, cut=0 if status != "for_sale" else 15_000)
    # The store gets both in order; the index gets them swapped.
    for at, status in ((905, "pending"), (2480, "for_sale")):
        h = home(13)
        h.publish(at, cut=5_000, lag_s=3, index_ms=48_000)
        h.publish(at + 20, status, cut=5_000 if status == "for_sale" else 0, lag_s=2)
    for at, status in ((1175, "sold"), (1800, "off_market")):
        home().publish(at, status, index_failed="timeout after 2000 ms")
    # Healed by the next version ten seconds later.
    h = home()
    h.publish(1530, cut=10_000, lag_s=2, index_failed="timeout after 2000 ms")
    h.publish(1540, "pending", lag_s=2)
    # The first visitor of the hour reads the store a moment before the write.
    for at, status, cut in ((2190, "pending", 0), (2655, "for_sale", 20_000)):
        h = home(16, at + 5)
        h.publish(at, status, cut=cut, lag_s=4, store_ms=60, evict_ms=30)
        h.view(at + 3.98, 640)
    h = home(11, 1900)
    h.view(1890, 45)
    h.publish(2350, "pending", evict_failed="connection refused")
    home(15).publish(1420, "pending", arrives=False)
    # One version number, two contents.
    h = home()
    h.publish(1010, "pending", lag_s=3)
    h.publish(1100, "for_sale", cut=12_000, lag_s=3, same_version=True)
    # Still on its way when the log ends.
    home().publish(3588, "pending", lag_s=30)

    for n, street in streets:
        b.start(n, street)
        b.views(b.random.randint(6, 12))
        if n % 3:
            b.publish(b.random.randint(200, 3200), b.random.choice(("for_sale", "pending", "sold")),
                      cut=b.random.choice((0, 5_000, 10_000)) or 5_000)
    b.s.views.append((START + HOUR, b.home, 40))
    b.s.views.append((START + HOUR - 1200, b.home, 40))
    return b.s


@lru_cache(maxsize=1)
def sample_log() -> str:
    lines, _ = replay(build())
    return "\n".join(x.dump() for x in sorted(lines, key=lambda x: x.t)) + "\n"
