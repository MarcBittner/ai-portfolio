"""Three synthetic game telemetry pipelines and their current settings. All numbers are
fictional."""

from __future__ import annotations

from dataclasses import dataclass, field

# Hour-of-day traffic shape (UTC) for a global casual-games audience, 1.0 = daily mean.
DIURNAL = [0.62, 0.55, 0.50, 0.48, 0.50, 0.58, 0.70, 0.82, 0.92, 0.98, 1.02, 1.05,
           1.08, 1.10, 1.12, 1.15, 1.18, 1.22, 1.28, 1.32, 1.30, 1.22, 1.00, 0.80]
LIVE_OPS_HOURS = (18, 19, 20)


@dataclass(frozen=True)
class Setting:
    shards: int | str
    flush_s: int
    interval_min: int
    size: str
    debug_keep: float = 1.0

    def label(self) -> str:
        sh = ("on-demand" if self.shards == "on_demand"
              else f"{self.shards} shard{'' if self.shards == 1 else 's'}")
        keep = "" if self.debug_keep == 1.0 else f", keep {int(self.debug_keep * 100)}% debug"
        return (f"{sh}, flush {self.flush_s}s, merge every {self.interval_min} min "
                f"on {self.size}{keep}")

    def as_dict(self) -> dict:
        return {"shards": self.shards, "flush_s": self.flush_s, "interval_min": self.interval_min,
                "size": self.size, "debug_keep": self.debug_keep}


@dataclass(frozen=True)
class Pipeline:
    name: str
    purpose: str
    events_per_day: float
    event_kb: float
    debug_frac: float
    debug_sampling_ok: bool
    freshness_slo_min: float
    completeness_slo: float
    live_ops_boost: float
    current: Setting
    partitions: int = 4
    burst: float = 1.3
    notes: list[str] = field(default_factory=list)

    def hourly(self) -> list[float]:
        shape = [m * (self.live_ops_boost if h in LIVE_OPS_HOURS else 1.0)
                 for h, m in enumerate(DIURNAL)]
        return [self.events_per_day * x / sum(shape) for x in shape]


PIPELINES = [
    Pipeline(
        name="GAMEPLAY_EVENTS",
        purpose="Level starts, wins, boosters and session events from every puzzle title, feeding "
                "the live-ops dashboard. A tournament runs 18:00-21:00 UTC and nearly triples "
                "traffic",
        events_per_day=1.2e9, event_kb=0.8, debug_frac=0.35, debug_sampling_ok=True,
        freshness_slo_min=15, completeness_slo=0.999, live_ops_boost=2.6,
        current=Setting(shards=80, flush_s=60, interval_min=1, size="MEDIUM"),
        notes=["Provisioned for a tournament peak all day", "Small files every minute",
               "35% of events are client debug logs"],
    ),
    Pipeline(
        name="AD_REVENUE_EVENTS",
        purpose="Ad impressions and in-app purchases. User acquisition adjusts bids from this "
                "table, so it must be fresh within 10 minutes and nothing may be sampled",
        events_per_day=4.0e8, event_kb=1.2, debug_frac=0.0, debug_sampling_ok=False,
        freshness_slo_min=10, completeness_slo=0.9999, live_ops_boost=1.4,
        current=Setting(shards="on_demand", flush_s=300, interval_min=2, size="LARGE"),
        notes=["On-demand stream for a steady, predictable load",
               "LARGE warehouse for a small merge"],
    ),
    Pipeline(
        name="STORE_RECEIPTS",
        purpose="Validated store receipts for finance. Low volume, 4-minute freshness, "
                "and every event must land",
        events_per_day=3.0e6, event_kb=2.0, debug_frac=0.0, debug_sampling_ok=False,
        freshness_slo_min=4, completeness_slo=1.0, live_ops_boost=1.8,
        current=Setting(shards=1, flush_s=60, interval_min=1, size="XSMALL"),
        notes=["Already at the smallest settings its SLO allows"],
    ),
]


def get(name: str) -> Pipeline | None:
    return next((p for p in PIPELINES if p.name == name), None)
