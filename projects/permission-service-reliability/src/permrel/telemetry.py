"""Synthetic telemetry for a Zanzibar-style permission service (check API, dispatch cache,
relational datastore). Everything is generated from a seed, so an incident is reproducible."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any

N = 120
REGIONS = ("us-east", "eu-west")
METRICS = ("rps", "p99_ms", "err_pct", "cache_hit", "conn_pct", "ds_p99_ms", "cpu_pct", "watch_lag_s",
           "canary_ok", "ds_nodes_up")
BASE = {"rps": 4200.0, "p99_ms": 14.0, "err_pct": 0.01, "cache_hit": 93.0, "conn_pct": 42.0,
        "ds_p99_ms": 6.0, "cpu_pct": 38.0, "watch_lag_s": 0.4, "canary_ok": 100.0, "ds_nodes_up": 5.0}
NOISE = {"rps": 0.03, "p99_ms": 0.06, "err_pct": 0.0, "cache_hit": 0.01, "conn_pct": 0.03,
         "ds_p99_ms": 0.06, "cpu_pct": 0.03, "watch_lag_s": 0.1, "canary_ok": 0.0, "ds_nodes_up": 0.0}
SLO_P99_MS = 50.0
SLO_AVAILABILITY = 99.95
CLASSES = ("bad_deploy", "saturation", "dependency_failure", "noisy_alert", "config_drift", "false_alarm")

PROMQL = {
    "rps": 'sum(rate(grpc_server_handled_total{{method="CheckPermission",region="{r}"}}[1m]))',
    "p99_ms": 'histogram_quantile(0.99, sum by (le) (rate(grpc_server_handling_seconds_bucket{{method="CheckPermission",region="{r}"}}[5m]))) * 1000',
    "err_pct": '100 * sum(rate(grpc_server_handled_total{{method="CheckPermission",region="{r}",grpc_code=~"Unavailable|DeadlineExceeded|Internal"}}[5m])) / sum(rate(grpc_server_handled_total{{method="CheckPermission",region="{r}"}}[5m]))',
    "cache_hit": '100 * sum(rate(dispatch_cache_hits_total{{region="{r}"}}[5m])) / sum(rate(dispatch_cache_lookups_total{{region="{r}"}}[5m]))',
    "conn_pct": '100 * datastore_pool_in_use{{region="{r}"}} / datastore_pool_max{{region="{r}"}}',
    "ds_p99_ms": 'histogram_quantile(0.99, sum by (le) (rate(datastore_query_seconds_bucket{{region="{r}"}}[5m]))) * 1000',
    "cpu_pct": '100 * avg(rate(container_cpu_usage_seconds_total{{pod=~"permsvc-.*",region="{r}"}}[5m]))',
    "watch_lag_s": 'max(watch_revision_lag_seconds{{region="{r}"}})',
    "canary_ok": '100 * avg_over_time(probe_success{{job="canary-check",region="{r}"}}[5m])',
    "ds_nodes_up": 'count(up{{job="datastore",region="{r}"}} == 1)',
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
    "bad_deploy": ("CheckLatencyP99High", "p99_ms", SLO_P99_MS, 3, "us-east"),
    "saturation": ("CheckErrorBudgetFastBurn", "err_pct", 0.72, 3, "us-east"),
    "dependency_failure": ("CheckErrorBudgetFastBurn", "err_pct", 0.72, 3, "us-east"),
    "noisy_alert": ("WatchLagHigh", "watch_lag_s", 5.0, 3, "us-east"),
    "config_drift": ("CheckLatencyP99High", "p99_ms", SLO_P99_MS, 3, "eu-west"),
    "false_alarm": ("CanaryCheckFailing", "canary_ok", 99.0, 3, "us-east"),
}
TITLES = {
    "bad_deploy": "Check latency climbing right after a rollout",
    "saturation": "Check errors and timeouts under heavy load",
    "dependency_failure": "Check errors with a healthy-looking fleet",
    "noisy_alert": "Watch lag alert pages the on-call",
    "config_drift": "Latency high in one region only",
    "false_alarm": "Canary check failing, customers quiet",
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

    if cls == "bad_deploy":
        for reg, off in ((primary, 0), (other, 6)):
            add("p99_ms", reg, lambda t, b, o=off: b + 120 * f * sh(t, o))
            add("cache_hit", reg, lambda t, b, o=off: b - 58 * f * sh(t, o))
            add("err_pct", reg, lambda t, b, o=off: b + 0.35 * f * sh(t, o))
            add("cpu_pct", reg, lambda t, b, o=off: b + 30 * f * sh(t, o))
            add("ds_p99_ms", reg, lambda t, b, o=off: b + 4 * f * sh(t, o))
            add("conn_pct", reg, lambda t, b, o=off: b + 10 * f * sh(t, o))
        inc.regions = (primary, other)
        inc.deploys.append({"t": t0 - 2, "region": primary, "service": "permsvc", "from": "v1.30.4",
                            "to": "v1.31.0", "team": "platform", "migration": False})
        inc.deploys.append({"t": t0 + 4, "region": other, "service": "permsvc", "from": "v1.30.4",
                            "to": "v1.31.0", "team": "platform", "migration": False})
    elif cls == "saturation":
        for reg in (primary, other):
            add("rps", reg, lambda t, b: b * (1 + 1.4 * f * sh(t)))
            add("cpu_pct", reg, lambda t, b: b + 58 * f * sh(t))
            add("conn_pct", reg, lambda t, b: b + 55 * f * sh(t))
            add("p99_ms", reg, lambda t, b: b + 90 * f * sh(t))
            add("err_pct", reg, lambda t, b: b + 1.6 * f * sh(t))
            add("cache_hit", reg, lambda t, b: b - 8 * f * sh(t))
            add("ds_p99_ms", reg, lambda t, b: b + 25 * f * sh(t))
        inc.regions = (primary, other)
    elif cls == "dependency_failure":
        add("ds_nodes_up", primary, lambda t, b: b - (1 if sh(t) > 0 else 0))
        add("ds_p99_ms", primary, lambda t, b: b + 150 * f * sh(t))
        add("p99_ms", primary, lambda t, b: b + 110 * f * sh(t))
        add("err_pct", primary, lambda t, b: b + 2.2 * f * sh(t))
        add("conn_pct", primary, lambda t, b: b + 40 * f * sh(t))
        add("cpu_pct", primary, lambda t, b: b - 6 * sh(t))
        add("cache_hit", primary, lambda t, b: b - 3 * sh(t))
    elif cls == "config_drift":
        add("cache_hit", primary, lambda t, b: b - 88 * sh(t))
        add("p99_ms", primary, lambda t, b: b + 62 * f * sh(t))
        add("ds_p99_ms", primary, lambda t, b: b + 12 * f * sh(t))
        add("cpu_pct", primary, lambda t, b: b + 20 * f * sh(t))
        add("conn_pct", primary, lambda t, b: b + 25 * f * sh(t))
        add("err_pct", primary, lambda t, b: b + 0.15 * f * sh(t))
    elif cls == "noisy_alert":
        end = t0 + 6

        def lag(t, b):
            if t < t0 or t >= end:
                return b
            return b + 8.6 * f * min(1.0, (t - t0 + 1) / 2)
        add("watch_lag_s", primary, lag)
        add("p99_ms", primary, lambda t, b: b + (1.5 if t0 <= t < end else 0))
    elif cls == "false_alarm":
        add("canary_ok", primary, lambda t, b: 0.0 if t >= t0 and (recover is None or t < recover) else b)

    for reg in REGIONS:
        for m in METRICS:
            fn = eff.get(reg, {}).get(m)
            s = []
            for t in range(N):
                b = BASE[m] * (1 + rng.uniform(-NOISE[m], NOISE[m])) if NOISE[m] else BASE[m]
                if m == "watch_lag_s":
                    b = BASE[m] + rng.uniform(0, NOISE[m])
                v = fn(t, b) if fn else b
                lo, hi = (0, 100) if m.endswith(("pct", "hit", "ok")) else (0, 1e9)
                s.append(round(max(lo, min(hi, v)), 3))
            inc.series[(m, reg)] = s

    _decorate(inc, rng, primary, other, distractor)
    if confound and cls != "bad_deploy":
        inc.deploys.append({"t": t0 - 8, "region": other if confound == "other" else primary, "service": "permsvc",
                            "from": "v1.30.4", "to": "v1.30.5", "team": "identity", "migration": False})
    ak, am, th, fm, ar = ALERTS[cls]
    inc.alert = {"name": ak, "metric": am, "threshold": th, "for_min": fm, "region": primary}
    inc.alert.update(_breach(inc))
    return inc


def _log(inc: Incident, t: int, region: str, level: str, msg: str, count: int = 1, src: str = "permsvc"):
    inc.logs.append({"t": t, "region": region, "level": level, "msg": msg, "count": count, "src": src})


def _decorate(inc: Incident, rng: random.Random, p: str, o: str, distractor: bool) -> None:
    t0, cls = inc.t0, inc.cls
    for t in range(5, N, 17):
        _log(inc, t, p, "INFO", "checkpoint: revision cache refreshed", 1)
    if distractor and cls != "bad_deploy":
        inc.deploys.append({"t": max(2, t0 - 55 - rng.randint(0, 6)), "region": p, "service": "permsvc",
                            "from": "v1.30.3", "to": "v1.30.4", "team": "platform", "migration": False})
    inc.config = {r: [] for r in REGIONS}
    if cls == "bad_deploy":
        _log(inc, t0, p, "WARN", "dispatch cache cold after rollout: namespace config cache rebuilt", 40)
        _log(inc, t0 + 3, p, "WARN", "check slow: 3 dispatch cache misses, 2 datastore reads", 900)
        inc.traces = _traces(p, [("api.CheckPermission", 168), ("dispatch.check", 160), ("cache.lookup miss", 3),
                                 ("datastore.read", 41), ("datastore.read", 38)])
    elif cls == "saturation":
        _log(inc, t0 + 2, p, "WARN", "datastore connection pool exhausted: waited 82ms for a connection", 1400)
        _log(inc, t0 + 3, p, "ERROR", "rpc error: code = DeadlineExceeded desc = check deadline exceeded", 620)
        _log(inc, t0 + 4, p, "INFO", "tenant importer-batch-7: 9,800 checks/s (limit 1,000/s not enforced on this path)", 12)
        inc.traces = _traces(p, [("api.CheckPermission", 112), ("pool.acquire", 85), ("dispatch.check", 20),
                                 ("datastore.read", 7)])
    elif cls == "dependency_failure":
        _log(inc, t0, p, "ERROR", "datastore: range r1042 lost quorum, node n3 unreachable", 30)
        _log(inc, t0 + 2, p, "ERROR", "rpc error: code = Unavailable desc = datastore unavailable: context deadline exceeded", 780)
        _log(inc, t0 + 3, p, "WARN", "datastore read retry 3/3 on n3 failed", 2100)
        inc.traces = _traces(p, [("api.CheckPermission", 1950), ("dispatch.check", 1940), ("datastore.read n3", 1900),
                                 ("datastore.read n3 retry", 1900)])
    elif cls == "config_drift":
        _log(inc, t0 - 1, p, "INFO", "config reload: dispatch-cache-enabled=false (source: configmap edit)", 1)
        _log(inc, t0 + 2, p, "WARN", "dispatch cache disabled: every check reads the datastore", 700)
        inc.config[p] = [{"key": "dispatch-cache-enabled", "declared": "true", "live": "false"}]
        inc.config_events.append({"t": t0 - 1, "region": p, "what": "configmap permsvc-config edited with kubectl, no pull request"})
        inc.traces = _traces(p, [("api.CheckPermission", 74), ("dispatch.check", 68), ("cache.lookup disabled", 0),
                                 ("datastore.read", 33), ("datastore.read", 31)])
    elif cls == "noisy_alert":
        _log(inc, t0 - 1, p, "INFO", "bulk WriteRelationships: 2,100,000 relationships from job import-batch-118", 1)
        _log(inc, t0 + 1, p, "WARN", "watch stream behind head revision by 8s while bulk write commits", 24)
        _log(inc, t0 + 6, p, "INFO", "watch stream caught up", 1)
        inc.traces = _traces(p, [("api.CheckPermission", 13), ("dispatch.check", 9), ("cache.lookup hit", 1)])
    elif cls == "false_alarm":
        _log(inc, t0, p, "WARN", "canary-check: probe auth failed: 401 token expired", 20, "canary-check")
        _log(inc, t0 + 1, p, "INFO", "rejected request from principal canary: token expired", 20)
        inc.traces = _traces(p, [("api.CheckPermission", 12), ("dispatch.check", 8), ("cache.lookup hit", 1)])


def _traces(region: str, spans: list[tuple[str, int]]) -> list[dict[str, Any]]:
    return [{"id": f"tr-{region}-{i}", "region": region, "spans": [{"name": n, "ms": ms + i * 3} for n, ms in spans]}
            for i in range(1, 4)]


def seeded() -> dict[str, Incident]:
    return {c: build(c, c, seed=100 + i) for i, c in enumerate(CLASSES)}


SEEDED_KEYS = {
    "bad_deploy": "Bad deploy", "saturation": "Saturation", "dependency_failure": "Dependency failure",
    "noisy_alert": "Noisy alert", "config_drift": "Config drift", "false_alarm": "False alarm",
}
