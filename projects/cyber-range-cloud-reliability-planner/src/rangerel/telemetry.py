"""Synthetic telemetry for a cyber-range build service that creates and tears down short-lived
ranges (groups of VMs on a private network) in public cloud. Everything is generated from a seed,
so an incident is reproducible."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any

N = 120
REGIONS = ("aws-us-east", "gcp-us-central")
METRICS = ("builds_pm", "spinup_min", "fail_pct", "warm_hit", "quota_pct", "api_s", "worker_pct",
           "orphans", "probe_ok", "zones_up")
BASE = {"builds_pm": 40.0, "spinup_min": 6.0, "fail_pct": 0.1, "warm_hit": 93.0, "quota_pct": 42.0,
        "api_s": 0.6, "worker_pct": 38.0, "orphans": 2.0, "probe_ok": 100.0, "zones_up": 3.0}
NOISE = {"builds_pm": 0.03, "spinup_min": 0.06, "fail_pct": 0.0, "warm_hit": 0.01, "quota_pct": 0.03,
         "api_s": 0.06, "worker_pct": 0.03, "orphans": 1.0, "probe_ok": 0.0, "zones_up": 0.0}
SLO_SPINUP_MIN = 15.0
SLO_SUCCESS = 99.5
CLASSES = ("bad_image", "quota_exhausted", "provider_outage", "noisy_alert", "config_drift", "false_alarm")

PROMQL = {
    "builds_pm": 'sum(rate(range_vm_provision_requests_total{{region="{r}"}}[1m])) * 60',
    "spinup_min": 'histogram_quantile(0.95, sum by (le) (rate(range_ready_seconds_bucket{{region="{r}"}}[10m]))) / 60',
    "fail_pct": '100 * sum(rate(range_build_total{{region="{r}",result="failed"}}[5m])) / sum(rate(range_build_total{{region="{r}"}}[5m]))',
    "warm_hit": '100 * sum(rate(warm_pool_hits_total{{region="{r}"}}[5m])) / sum(rate(warm_pool_requests_total{{region="{r}"}}[5m]))',
    "quota_pct": '100 * cloud_vcpu_quota_used{{region="{r}"}} / cloud_vcpu_quota_limit{{region="{r}"}}',
    "api_s": 'histogram_quantile(0.95, sum by (le) (rate(cloud_api_request_seconds_bucket{{region="{r}"}}[5m])))',
    "worker_pct": '100 * avg(rate(container_cpu_usage_seconds_total{{pod=~"range-builder-.*",region="{r}"}}[5m]))',
    "orphans": 'count(range_expired_not_torn_down{{region="{r}"}})',
    "probe_ok": '100 * avg_over_time(probe_success{{job="canary-range",region="{r}"}}[5m])',
    "zones_up": 'count(zone_placement_ok{{region="{r}"}} == 1)',
}


@dataclass
class Incident:
    key: str
    cls: str
    title: str
    t0: int
    regions: tuple[str, ...]
    seed: int
    series: dict[tuple[str, str], list[float]] = field(default_factory=dict)
    logs: list[dict[str, Any]] = field(default_factory=list)
    deploys: list[dict[str, Any]] = field(default_factory=list)
    config: dict[str, list[dict[str, str]]] = field(default_factory=dict)
    config_events: list[dict[str, Any]] = field(default_factory=list)
    traces: list[dict[str, Any]] = field(default_factory=list)
    alert: dict[str, Any] = field(default_factory=dict)
    scale: float = 1.0
    mitigated_at: int | None = None

    def clock(self, t: int) -> str:
        m = 14 * 60 + t
        return f"{m // 60 % 24:02d}:{m % 60:02d}Z"


def _shape(t: int, t0: int, rec: int | None, ramp: int = 3) -> float:
    if t < t0:
        return 0.0
    up = min(1.0, (t - t0 + 1) / ramp)
    if rec is not None and t >= rec:
        return max(0.0, up * (1 - (t - rec + 1) / 4))
    return up


def _breach(inc: Incident) -> dict[str, Any]:
    a = inc.alert
    r = a["region"]
    s = inc.series[(a["metric"], r)]
    run = 0
    for t, v in enumerate(s):
        run = run + 1 if v > a["threshold"] else 0
        if run >= a["for_min"]:
            return {"fired_at": t, "region": r}
    return {"fired_at": None, "region": r}


ALERTS = {
    "bad_image": ("RangeSpinUpSlow", "spinup_min", SLO_SPINUP_MIN, 3, "aws-us-east"),
    "quota_exhausted": ("RangeBuildFastBurn", "fail_pct", 7.2, 3, "aws-us-east"),
    "provider_outage": ("RangeBuildFastBurn", "fail_pct", 7.2, 3, "aws-us-east"),
    "noisy_alert": ("ExpiredRangesNotTornDown", "orphans", 25.0, 3, "aws-us-east"),
    "config_drift": ("RangeSpinUpSlow", "spinup_min", SLO_SPINUP_MIN, 3, "gcp-us-central"),
    "false_alarm": ("CanaryRangeFailing", "probe_ok", 99.0, 3, "aws-us-east"),
}
TITLES = {
    "bad_image": "Range spin-up slow right after an image release",
    "quota_exhausted": "Range builds failing while a large exercise starts",
    "provider_outage": "Range builds failing, builder fleet looks idle",
    "noisy_alert": "Teardown backlog alert after an exercise ends",
    "config_drift": "Spin-up slow in one cloud only",
    "false_alarm": "Canary range failing, trainee ranges fine",
}
SERVICE = "range-image"
SEEDED_KEYS = {
    "bad_image": "Bad image release", "quota_exhausted": "Quota exhausted", "provider_outage": "Provider zone outage",
    "noisy_alert": "Noisy alert", "config_drift": "Config drift", "false_alarm": "False alarm",
}


def build(key: str, cls: str, seed: int, t0: int = 70, recover: int | None = None,
          region: str | None = None, scale: float = 1.0, distractor: bool = True, confound: str | None = None) -> Incident:
    rng = random.Random(seed)
    primary = region or ALERTS[cls][4]
    other = [r for r in REGIONS if r != primary][0]
    inc = Incident(key, cls, TITLES[cls], t0, (primary,), seed, scale=scale, mitigated_at=recover)
    sh = lambda t, off=0: _shape(t, t0 + off, None if recover is None else recover + off)  # noqa: E731
    f = scale
    eff: dict[str, dict[str, Any]] = {}

    def add(metric: str, reg: str, fn):
        eff.setdefault(reg, {})[metric] = fn

    if cls == "bad_image":
        for reg, off in ((primary, 0), (other, 6)):
            add("spinup_min", reg, lambda t, b, o=off: b + 14 * f * sh(t, o))
            add("warm_hit", reg, lambda t, b, o=off: b - 58 * f * sh(t, o))
            add("fail_pct", reg, lambda t, b, o=off: b + 3.5 * f * sh(t, o))
            add("worker_pct", reg, lambda t, b, o=off: b + 30 * f * sh(t, o))
            add("api_s", reg, lambda t, b, o=off: b + 0.4 * f * sh(t, o))
            add("quota_pct", reg, lambda t, b, o=off: b + 10 * f * sh(t, o))
        inc.regions = (primary, other)
        inc.deploys.append({"t": t0 - 2, "region": primary, "service": SERVICE, "from": "2026.11.2",
                            "to": "2026.12.0", "team": "images", "migration": False})
        inc.deploys.append({"t": t0 + 4, "region": other, "service": SERVICE, "from": "2026.11.2",
                            "to": "2026.12.0", "team": "images", "migration": False})
    elif cls == "quota_exhausted":
        for reg in (primary, other):
            add("builds_pm", reg, lambda t, b: b * (1 + 1.4 * f * sh(t)))
            add("worker_pct", reg, lambda t, b: b + 58 * f * sh(t))
            add("quota_pct", reg, lambda t, b: b + 55 * f * sh(t))
            add("spinup_min", reg, lambda t, b: b + 11 * f * sh(t))
            add("fail_pct", reg, lambda t, b: b + 16 * f * sh(t))
            add("warm_hit", reg, lambda t, b: b - 8 * f * sh(t))
            add("api_s", reg, lambda t, b: b + 2.5 * f * sh(t))
        inc.regions = (primary, other)
    elif cls == "provider_outage":
        add("zones_up", primary, lambda t, b: b - (1 if sh(t) > 0 else 0))
        add("api_s", primary, lambda t, b: b + 15 * f * sh(t))
        add("spinup_min", primary, lambda t, b: b + 12 * f * sh(t))
        add("fail_pct", primary, lambda t, b: b + 22 * f * sh(t))
        add("quota_pct", primary, lambda t, b: b + 40 * f * sh(t))
        add("worker_pct", primary, lambda t, b: b - 6 * sh(t))
        add("warm_hit", primary, lambda t, b: b - 3 * sh(t))
    elif cls == "config_drift":
        add("warm_hit", primary, lambda t, b: b - 88 * sh(t))
        add("spinup_min", primary, lambda t, b: b + 14 * f * sh(t))
        add("api_s", primary, lambda t, b: b + 1.2 * f * sh(t))
        add("worker_pct", primary, lambda t, b: b + 20 * f * sh(t))
        add("quota_pct", primary, lambda t, b: b + 25 * f * sh(t))
        add("fail_pct", primary, lambda t, b: b + 1.5 * f * sh(t))
    elif cls == "noisy_alert":
        end = t0 + 6

        def backlog(t, b):
            if t < t0 or t >= end:
                return b
            return b + 40 * f * min(1.0, (t - t0 + 1) / 2)
        add("orphans", primary, backlog)
        add("spinup_min", primary, lambda t, b: b + (0.5 if t0 <= t < end else 0))
    elif cls == "false_alarm":
        add("probe_ok", primary, lambda t, b: 0.0 if t >= t0 and (recover is None or t < recover) else b)

    for reg in REGIONS:
        for m in METRICS:
            fn = eff.get(reg, {}).get(m)
            s = []
            for t in range(N):
                b = BASE[m] * (1 + rng.uniform(-NOISE[m], NOISE[m])) if NOISE[m] else BASE[m]
                if m == "orphans":
                    b = BASE[m] + rng.uniform(0, NOISE[m])
                v = fn(t, b) if fn else b
                lo, hi = (0, 100) if m.endswith(("pct", "hit", "ok")) else (0, 1e9)
                s.append(round(max(lo, min(hi, v)), 3))
            inc.series[(m, reg)] = s

    _decorate(inc, rng, primary, other, distractor)
    if confound and cls != "bad_image":
        inc.deploys.append({"t": t0 - 8, "region": other if confound == "other" else primary, "service": SERVICE,
                            "from": "2026.11.2", "to": "2026.11.3", "team": "scenarios", "migration": False})
    ak, am, th, fm, _ = ALERTS[cls]
    inc.alert = {"name": ak, "metric": am, "threshold": th, "for_min": fm, "region": primary}
    inc.alert.update(_breach(inc))
    return inc


def _log(inc: Incident, t: int, region: str, level: str, msg: str, count: int = 1, src: str = "range-builder"):
    inc.logs.append({"t": t, "region": region, "level": level, "msg": msg, "count": count, "src": src})


def _decorate(inc: Incident, rng: random.Random, p: str, o: str, distractor: bool) -> None:
    t0, cls = inc.t0, inc.cls
    for t in range(5, N, 17):
        _log(inc, t, p, "INFO", "reconcile: 14 ranges healthy, 0 expired", 1)
    if distractor and cls != "bad_image":
        inc.deploys.append({"t": max(2, t0 - 55 - rng.randint(0, 6)), "region": p, "service": SERVICE,
                            "from": "2026.11.1", "to": "2026.11.2", "team": "images", "migration": False})
    inc.config = {r: [] for r in REGIONS}
    if cls == "bad_image":
        _log(inc, t0, p, "WARN", "warm pool miss after image release: booting from the cold base image", 40)
        _log(inc, t0 + 3, p, "WARN", "range ready slow: 3 warm pool misses, first-boot patching ran 9 min", 900)
        inc.traces = _traces(p, [("range.build", 1020), ("net.create", 40), ("warm_pool.claim miss", 6),
                                 ("vm.boot + first-boot patching", 540), ("vm.boot + first-boot patching", 520)])
    elif cls == "quota_exhausted":
        _log(inc, t0 + 2, p, "ERROR", "cloud api: VcpuLimitExceeded: requested 24 vCPU, 0 remaining in quota", 1400)
        _log(inc, t0 + 3, p, "ERROR", "range build failed: could not place 6 of 8 VMs", 620)
        _log(inc, t0 + 4, p, "INFO", "cohort exercise-cohort-7: 60 ranges requested in 4 min (no wave limit on this path)", 12)
        inc.traces = _traces(p, [("range.build", 480), ("quota.reserve", 1), ("vm.create retry", 300), ("vm.create retry", 140)])
    elif cls == "provider_outage":
        _log(inc, t0, p, "ERROR", "cloud api: InsufficientInstanceCapacity in zone c, zone placement failing", 30)
        _log(inc, t0 + 2, p, "ERROR", "range build failed: provider unavailable: request timed out after 60 s", 780)
        _log(inc, t0 + 3, p, "WARN", "vm.create retry 3/3 in zone c failed", 2100)
        inc.traces = _traces(p, [("range.build", 960), ("net.create", 45), ("vm.create zone c", 900), ("vm.create zone c retry", 900)])
    elif cls == "config_drift":
        _log(inc, t0 - 1, p, "INFO", "launch template reloaded: warm_pool_size=0 (source: console edit)", 1)
        _log(inc, t0 + 2, p, "WARN", "warm pool empty: every VM boots from the base image", 700)
        inc.config[p] = [{"key": "warm_pool_size", "declared": "12", "live": "0"}]
        inc.config_events.append({"t": t0 - 1, "region": p, "what": "launch template edited in the cloud console, no pull request"})
        inc.traces = _traces(p, [("range.build", 900), ("net.create", 38), ("warm_pool.claim empty", 0),
                                 ("vm.boot", 330), ("vm.boot", 320)])
    elif cls == "noisy_alert":
        _log(inc, t0 - 1, p, "INFO", "exercise ex-2291 ended: tearing down 48 ranges (scheduled)", 1)
        _log(inc, t0 + 1, p, "WARN", "teardown queue behind: 48 expired ranges waiting for the delete budget", 24)
        _log(inc, t0 + 6, p, "INFO", "teardown queue drained", 1)
        inc.traces = _traces(p, [("range.build", 410), ("net.create", 38), ("warm_pool.claim hit", 3)])
    elif cls == "false_alarm":
        _log(inc, t0, p, "WARN", "canary-range: build rejected: 401 service account key expired", 20, "canary-range")
        _log(inc, t0 + 1, p, "INFO", "rejected request from principal canary-range: key expired", 20)
        inc.traces = _traces(p, [("range.build", 410), ("net.create", 38), ("warm_pool.claim hit", 3)])


def _traces(region: str, spans: list[tuple[str, int]]) -> list[dict[str, Any]]:
    return [{"id": f"tr-{region}-{i}", "region": region, "spans": [{"name": n, "s": sec + i * 3} for n, sec in spans]}
            for i in range(1, 4)]


def seeded() -> dict[str, Incident]:
    return {c: build(c, c, seed=100 + i) for i, c in enumerate(CLASSES)}
