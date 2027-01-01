"""The made-up evening. Times are seconds since 20:00:00 by the venue clock (UTC)."""

import math
import random
import tomllib
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import cached_property, lru_cache
from pathlib import Path

ASSUMPTIONS = tomllib.loads((Path(__file__).parent / "assumptions.toml").read_text())
START = 20 * 3600
TICK_HZ = 90_000


def seconds(clock: str) -> int:
    h, m, s = map(int, clock.split(":"))
    return h * 3600 + m * 60 + s - START


def frame_time(n: int) -> float:
    """When picture number n leaves the studio source, n counted from 20:00:00."""
    return n * 1001 / 60000


def first_frame_from(t: float) -> int:
    return math.ceil(t * 60000 / 1001 - 1e-9)


@lru_cache(maxsize=4)
def _jitter(seed: int) -> list[float]:
    rng = random.Random(seed)
    return [rng.uniform(-1, 1) for _ in range(65_536)]


@dataclass(frozen=True)
class Evening:
    rate_ppm: float
    rise: float  # ppm per minute, in the direction of the drift
    jitter_ms: float
    waiting_ms: float
    network_ms: float
    store_ms: float
    loss: float
    now: float
    next_break: float
    half_time: float
    seed: int
    walk_ms_per_frame: float

    @classmethod
    def prepared(cls, **changes) -> "Evening":
        d, e = ASSUMPTIONS["device"], ASSUMPTIONS["evening"]
        values = dict(
            rate_ppm=e["rate_at_loss_ppm"], rise=e["rate_rise_ppm_per_min"], jitter_ms=d["jitter_ms"],
            waiting_ms=d["waiting_time_ms"], network_ms=d["network_ms"], store_ms=d["store_ms"],
            loss=seconds(e["loss"]), now=seconds(e["now"]), next_break=seconds(e["next_break"]),
            half_time=seconds(e["half_time"]), seed=e["seed"], walk_ms_per_frame=d["walk_ms_per_frame"],
        )
        return cls(**values | changes)

    @cached_property
    def tai_base(self) -> int:
        """20:00:00 that evening on the common clock (TAI), in whole seconds."""
        day = datetime.fromisoformat(ASSUMPTIONS["evening"]["date"]).replace(tzinfo=UTC)
        return int(day.timestamp()) + START + ASSUMPTIONS["common_clock"]["tai_minus_utc_s"]

    def room_ms(self, slow: bool) -> float:
        room = self.waiting_ms - self.network_ms
        return room if slow else self.store_ms - room

    def error_ms(self, t: float) -> float:
        """How far the main device's stamps are behind the common clock (negative: ahead)."""
        dt = max(0.0, t - self.loss)
        size = (abs(self.rate_ppm) * dt + self.rise / 60 * dt * dt / 2) / 1000
        return math.copysign(size, self.rate_ppm)

    def arrival_ms(self, n: int) -> float:
        """How long picture n takes from the source to the receiver."""
        table = _jitter(self.seed)
        return self.network_ms + self.jitter_ms * table[n % len(table)]

    def stamp(self, n: int, error_ms: float = 0.0) -> int:
        """The 90 kHz stamp, not yet cut to 32 bits."""
        behind = math.floor(error_ms * TICK_HZ / 1000)
        return self.tai_base * TICK_HZ + n * 3003 // 2 - behind

    def arrival(self, n: int) -> float:
        return frame_time(n) + self.arrival_ms(n) / 1000

    def measured_ms(self, n: int, error_ms: float) -> float:
        """Arrival minus stamp minus the usual way: all the receiver can see of the sender's error."""
        arrived = (self.tai_base + self.arrival(n)) * TICK_HZ - self.stamp(n, error_ms)
        return arrived * 1000 / TICK_HZ - self.network_ms

    def lateness(self, n: int) -> float:
        """Positive: the picture arrived after it was due. Above store_ms - waiting_ms: kept too long."""
        return self.arrival_ms(n) + self.error_ms(frame_time(n)) - self.waiting_ms

    def is_lost(self, n: int) -> bool:
        late = self.lateness(n)
        return late > 0 or -late > self.store_ms

    def first_late(self, start: float, end: float) -> float | None:
        for n in range(first_frame_from(start), first_frame_from(end)):
            if self.is_lost(n):
                return frame_time(n)
        return None

    def reading(self, end: float) -> float:
        """The mean over the pictures of the seconds before `end`."""
        span = ASSUMPTIONS["forecast"]["reading_s"]
        frames = range(first_frame_from(end - span), first_frame_from(end))
        return sum(self.measured_ms(n, self.error_ms(frame_time(n))) for n in frames) / len(frames)

    def readings(self, until: float) -> list[tuple[float, float]]:
        span = ASSUMPTIONS["forecast"]["reading_s"]
        return [(t, self.reading(t)) for t in range(span, int(until) + 1, span)]
