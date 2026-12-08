"""Synthetic test farm: four worker pools and one 4,000-session run, all derived from
integer arithmetic so every number is reproducible."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

SPOT_DISCOUNT = 0.65
RUNS_PER_MONTH = 900
HOURS_PER_MONTH = 730
IDLE_TAIL_S = 60
MAX_BLAST_FLEET_PCT = 30.0
MAX_BLAST_POOLS = 2
UTIL_FLOOR = 0.25
FLAKY_MIN_RUNS = 30
FLAKY_MIN_RATE = 0.10
FLAKY_LIFT = 5.0


@dataclass
class Pool:
    name: str
    kind: str
    price_hr: float
    cold_start_s: int
    slots_per_worker: int
    warm_min: int
    max_workers: int
    wait_slo_s: int
    spot_share: float = 0.0
    spot_ok: bool = True
    images: dict[str, int] = field(default_factory=dict)
    sessions: int = 0
    arrival_window_s: int = 300
    dur_min: int = 20
    dur_max: int = 60

    def to_dict(self) -> dict:
        return asdict(self)


def seed_pools() -> list[Pool]:
    return [
        Pool("chromium-linux", "web browsers", 0.34, 45, 6, 0, 32, 30, images={
            "chromium-123": 24, "chromium-124": 8}, sessions=2800, arrival_window_s=900,
             dur_min=20, dur_max=50),
        Pool("ios-sim", "iOS simulators on Mac hosts", 1.30, 120, 4, 6, 12, 120, spot_ok=False,
             images={"xcode-16": 6}, sessions=240, dur_min=90, dur_max=150),
        Pool("android-emu", "Android emulators (KVM)", 0.68, 60, 6, 6, 16, 120, images={
            "emu-34": 16}, sessions=400, arrival_window_s=600, dur_min=50, dur_max=110),
        Pool("gpu-visual", "visual diff on GPU", 2.10, 90, 4, 4, 4, 120, images={"cuda-12": 4},
             sessions=160, dur_min=20, dur_max=40),
    ]


def hash32(i: int, salt: int) -> int:
    x = ((i + 1) * 2654435761 + salt * 40503) & 0xFFFFFFFF
    x ^= x >> 15
    x = (x * 2246822519) & 0xFFFFFFFF
    x ^= x >> 13
    return x


def workload(pool: Pool, salt: int) -> list[tuple[int, int]]:
    """(arrival_s, duration_s) per session, sorted by arrival."""
    n = pool.sessions
    out = []
    for i in range(n):
        arrival = (i * pool.arrival_window_s) // n
        dur = pool.dur_min + hash32(i, salt) % (pool.dur_max - pool.dur_min + 1)
        out.append((arrival, dur))
    return out
