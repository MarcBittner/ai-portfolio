"""Deterministic serverless-GPU simulator. All numbers the console shows come from here."""

from __future__ import annotations

from dataclasses import dataclass
from math import ceil

HORIZON_S = 3600.0
MAX_WORKERS_QUOTA = 8
IDLE_CHOICES = (5, 15, 30, 60, 120, 300)


@dataclass(frozen=True)
class Template:
    key: str
    title: str
    gpu: str
    price_per_s: float
    cold_start_s: float
    exec_s: float
    slo_p95_s: float
    shape: str


TEMPLATES: dict[str, Template] = {
    "image-gen": Template("image-gen", "Image generation (SDXL-class)", "24 GB GPU", 0.00031,
                          28.0, 6.0, 30.0, "bursty"),
    "chat-llm": Template("chat-llm", "Chat completion (7B-class)", "48 GB GPU", 0.00048,
                         40.0, 3.0, 12.0, "steady"),
    "speech-to-text": Template("speech-to-text", "Speech to text (batch)", "16 GB GPU",
                               0.00020, 9.0, 4.0, 30.0, "sparse"),
}


@dataclass(frozen=True)
class Config:
    workers_min: int
    workers_max: int
    idle_timeout_s: int

    def valid(self) -> str | None:
        if not 0 <= self.workers_min <= self.workers_max:
            return "workers_min must be between 0 and workers_max"
        if not 1 <= self.workers_max <= MAX_WORKERS_QUOTA:
            return f"workers_max must be 1..{MAX_WORKERS_QUOTA} (account quota)"
        if not 1 <= self.idle_timeout_s <= 3600:
            return "idle_timeout_s must be 1..3600"
        return None


DEFAULT_CONFIG = Config(workers_min=0, workers_max=3, idle_timeout_s=5)


class _Rng:
    """Small LCG: identical sequence on every Python build."""

    def __init__(self, seed: int):
        self.s = seed % 2147483647 or 1

    def u(self) -> float:
        self.s = (self.s * 48271) % 2147483647
        return self.s / 2147483647


def make_trace(shape: str, seed: int, exec_s: float) -> list[tuple[float, float]]:
    """(arrival_s, exec_s) pairs over one hour."""
    r = _Rng(seed)
    out: list[tuple[float, float]] = []

    def job(t: float):
        out.append((round(t, 2), round(exec_s * (0.7 + 0.6 * r.u()), 2)))

    if shape == "bursty":
        for burst in range(5):
            start = 120 + burst * 660 + r.u() * 120
            for _ in range(6 + int(r.u() * 5)):
                job(start + r.u() * 30)
    elif shape == "steady":
        t = 5.0
        while t < HORIZON_S - 30:
            job(t)
            t += 3.5 + r.u() * 9.0
    else:
        t = 60.0
        while t < HORIZON_S - 30:
            job(t)
            t += 120 + r.u() * 240
    out.sort()
    return out


@dataclass
class JobResult:
    arrival: float
    queue_s: float
    cold_s: float
    exec_s: float
    cold: bool

    @property
    def delay_s(self) -> float:
        return self.queue_s + self.cold_s

    @property
    def total_s(self) -> float:
        return self.delay_s + self.exec_s


@dataclass
class SimResult:
    jobs: list[JobResult]
    cost: float
    billed_s: float
    busy_s: float
    cold_starts: int
    p50_s: float
    p95_s: float

    def summary(self) -> dict:
        return {
            "jobs": len(self.jobs),
            "cold_starts": self.cold_starts,
            "p50_s": round(self.p50_s, 2),
            "p95_s": round(self.p95_s, 2),
            "cost": round(self.cost, 4),
            "billed_s": round(self.billed_s, 1),
            "utilization": round(self.busy_s / self.billed_s, 3) if self.billed_s else 0.0,
        }


def _pct(vals: list[float], p: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    return s[min(len(s) - 1, max(0, ceil(p * len(s)) - 1))]


def simulate(trace: list[tuple[float, float]], cfg: Config, tpl: Template,
             horizon: float | None = None) -> SimResult:
    """Replay jobs in arrival order. One job per worker; a worker stops idle_timeout_s
    after its last job unless it is one of workers_min (always on, billed throughout)."""
    end = horizon if horizon is not None else max(HORIZON_S, max((a for a, _ in trace), default=0) + 1)
    pool: list[dict] = []
    closed_cost_s = 0.0
    busy = 0.0
    cold_starts = 0
    jobs: list[JobResult] = []
    for _ in range(cfg.workers_min):
        pool.append({"born": 0.0, "free": 0.0, "always": True})

    for arrival, ex in sorted(trace):
        alive = []
        for w in pool:
            if w["always"] or arrival <= w["free"] + cfg.idle_timeout_s:
                alive.append(w)
            else:
                closed_cost_s += (w["free"] + cfg.idle_timeout_s) - w["born"]
        pool = alive
        idle = [w for w in pool if w["free"] <= arrival]
        if idle:
            w = max(idle, key=lambda x: x["free"])
            start, cold, queue = arrival, 0.0, 0.0
        elif len(pool) < cfg.workers_max:
            w = {"born": arrival, "free": arrival, "always": False}
            pool.append(w)
            start, cold, queue = arrival + tpl.cold_start_s, tpl.cold_start_s, 0.0
            cold_starts += 1
        else:
            w = min(pool, key=lambda x: x["free"])
            start, cold, queue = w["free"], 0.0, w["free"] - arrival
        w["free"] = start + ex
        busy += ex
        jobs.append(JobResult(arrival, queue, cold, ex, cold > 0))

    billed = closed_cost_s
    for w in pool:
        stop = end if w["always"] else min(end, w["free"] + cfg.idle_timeout_s)
        billed += max(0.0, stop - w["born"])
    totals = [j.total_s for j in jobs]
    return SimResult(jobs, billed * tpl.price_per_s, billed, busy, cold_starts,
                     _pct(totals, 0.5), _pct(totals, 0.95))


def candidates(trace: list[tuple[float, float]], tpl: Template, cap: int = MAX_WORKERS_QUOTA,
               horizon: float | None = None):
    """Every config on the grid with its simulated result."""
    out = []
    for mx in (1, 2, 3, 4, 6, 8):
        if mx > cap:
            continue
        for mn in (0, 1, 2):
            if mn > mx:
                continue
            for idle in IDLE_CHOICES:
                cfg = Config(mn, mx, idle)
                out.append((cfg, simulate(trace, cfg, tpl, horizon)))
    return out


def rank(trace, tpl: Template, cap: int = MAX_WORKERS_QUOTA, n: int = 3,
         horizon: float | None = None):
    """Cheapest configs that meet the p95 SLO; if none do, lowest p95. Distinct by cost."""
    allc = candidates(trace, tpl, cap, horizon)
    ok = [c for c in allc if c[1].p95_s <= tpl.slo_p95_s]
    pool = sorted(ok, key=lambda c: (c[1].cost, c[1].p95_s)) if ok else sorted(
        allc, key=lambda c: (c[1].p95_s, c[1].cost))
    seen, picked = set(), []
    for cfg, res in pool:
        key = round(res.cost, 3)
        if key in seen:
            continue
        seen.add(key)
        picked.append((cfg, res))
        if len(picked) == n:
            break
    return picked, bool(ok)
