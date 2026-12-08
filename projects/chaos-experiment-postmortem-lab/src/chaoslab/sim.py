"""Steady-state model of a small service graph under injected faults.

Every number is computed, not measured: per-service concurrency limits, retry and timeout cost, circuit breakers and replica placement give the
success rate and latency at the entry point. The model is deliberately small so each result can be explained line by line."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field

ENTRY = "edge-gateway"
ENTRY_RPS = 450.0
SLO_TARGET = 0.999
BUDGET_MIN = (1 - SLO_TARGET) * 30 * 24 * 60
HYP_SUCCESS = 0.995
HYP_P99_MS = 300.0
PAGE_BURN = 14.4
GUARD_MINUTES = 2
TIMELINE = 30
FAULT_START = 10
FAULT_LEN = 10
FAIL_FAST_S = 0.001
FALLBACK_S = 0.015
DEAD_UTIL = 99.0
TAIL = 2.2
CLOUD = {"a", "b", "c"}


@dataclass
class Dep:
    name: str
    fan: float
    timeout_ms: float
    retries: int
    critical: bool
    breaker: bool = False


@dataclass
class Service:
    name: str
    azs: list[str]
    conc: int
    lat_ms: float
    deps: list[Dep] = field(default_factory=list)

    @property
    def onprem(self) -> bool:
        return any(a not in CLOUD for a in self.azs)


def topology() -> dict[str, Service]:
    s = [
        Service("edge-gateway", ["a", "b", "c"], 200, 4, [Dep("vault-api", 1, 800, 0, True)]),
        Service("vault-api", ["a", "b", "c"], 40, 20, [Dep("session-cache", 2, 50, 3, False), Dep("credential-store", 1, 300, 1, True), Dep("secrets-broker", 0.3, 400, 2, True)]),
        Service("session-cache", ["a"], 400, 2),
        Service("credential-store", ["dc1", "dc2"], 60, 25),
        Service("secrets-broker", ["a", "b"], 40, 30, [Dep("hsm-agent", 1, 200, 0, True)]),
        Service("hsm-agent", ["dc1"], 30, 40),
    ]
    return {x.name: x for x in s}


@dataclass(frozen=True)
class Fault:
    kind: str
    target: str = ""
    value: float = 0.0

    @property
    def id(self) -> str:
        return "-".join(x for x in (self.kind, self.target, f"{self.value:g}" if self.value else "") if x)


def _alive(svc: Service, fault: Fault | None) -> int:
    azs = svc.azs
    if fault is None:
        return len(azs)
    if fault.kind == "pod_kill" and fault.target == svc.name:
        return max(0, len(azs) - 1)
    if fault.kind == "az_loss":
        return sum(1 for a in azs if a != fault.target)
    if fault.kind == "partition":
        return sum(1 for a in azs if a in CLOUD)
    return len(azs)


def solve(topo: dict[str, Service], fault: Fault | None = None) -> dict:
    alive = {n: _alive(s, fault) for n, s in topo.items()}
    extra_ms = {n: (fault.value if fault and fault.kind == "latency" and fault.target == n else 0.0) for n in topo}
    conc_f = {n: (fault.value if fault and fault.kind == "cpu_stress" and fault.target == n else 1.0) for n in topo}
    order = list(topo)
    pf = dict.fromkeys(topo, 0.0)
    st: dict[str, dict] = {}
    for _ in range(40):
        load = dict.fromkeys(topo, 0.0)
        load[ENTRY] = ENTRY_RPS
        served = {}
        for n in order:
            s = topo[n]
            served[n] = load[n] * (1 - pf[n])
            for d in s.deps:
                if _open(d, pf):
                    continue
                load[d.name] += served[n] * d.fan * (1 + d.retries * pf[d.name])
        new = {}
        for n in reversed(order):
            s = topo[n]
            t = (s.lat_ms + extra_ms[n]) / 1000
            ok_all = 1.0
            for d in s.deps:
                p = pf[d.name]
                if _open(d, pf):
                    t += d.fan * FAIL_FAST_S + (d.fan * FALLBACK_S if not d.critical else 0)
                    miss = 1.0
                else:
                    dt = st[d.name]["time_s"] if d.name in st else 0.0
                    t += d.fan * ((1 - p) * dt + p * (1 + d.retries) * d.timeout_ms / 1000)
                    miss = p
                    if dt * 1000 > d.timeout_ms:
                        miss = 1.0
                if d.critical:
                    ok_all *= 1 - min(1.0, d.fan * miss) if d.fan < 1 else 1 - miss
            cap_rps = alive[n] * s.conc * conc_f[n] / t if t > 0 else 0.0
            util = load[n] / cap_rps if cap_rps > 0 else DEAD_UTIL
            thru = 1.0 if util <= 1 else 1 / util
            fail = 1 - (thru * ok_all) if alive[n] > 0 else 1.0
            new[n] = fail
            st[n] = {"time_s": t, "util": util, "alive": alive[n], "load": load[n], "fail": fail}
        pf = {n: 0.5 * pf[n] + 0.5 * new[n] for n in topo}
    for n in topo:
        st[n]["fail"] = pf[n]
    entry = st[ENTRY]
    util_max = max((v["util"] for v in st.values() if v["alive"] > 0), default=0.0)
    p99 = min(topo[ENTRY].deps[0].timeout_ms, (entry["time_s"] * 1000) * TAIL * (1 + 4 * max(0.0, util_max - 0.7)))
    retry_storm = any(d.retries and not d.breaker and pf[d.name] > 0.5 and st[n]["util"] > 1 for n, s in topo.items() for d in s.deps)
    return {"error_pct": round(pf[ENTRY] * 100, 2), "p99_ms": round(p99, 1), "util_max": round(util_max, 2), "retry_storm": retry_storm, "services": {n: {k: (round(v, 3) if isinstance(v, float) else v) for k, v in x.items()} for n, x in st.items()}}


def _open(d: Dep, pf: dict) -> bool:
    return d.breaker and pf[d.name] > 0.5


def run(topo: dict[str, Service], fault: Fault, guard: bool = True) -> dict:
    base = solve(topo)
    hit = solve(topo, fault)
    rec = 6 if hit["retry_storm"] else 2
    err = []
    abort = None
    streak = 0
    for t in range(TIMELINE):
        if t < FAULT_START:
            e = base["error_pct"]
        elif t < FAULT_START + FAULT_LEN and abort is None:
            e = hit["error_pct"]
            streak = streak + 1 if (e / 100) / (1 - SLO_TARGET) > PAGE_BURN else 0
            if guard and streak >= GUARD_MINUTES:
                abort = t + 1
        else:
            since = t - (abort if abort is not None else FAULT_START + FAULT_LEN)
            e = base["error_pct"] + max(0.0, hit["error_pct"] - base["error_pct"]) * max(0.0, 1 - since / rec)
        err.append(round(e, 2))
    p99 = [base["p99_ms"] if t < FAULT_START or t >= (abort or FAULT_START + FAULT_LEN) + rec else hit["p99_ms"] for t in range(TIMELINE)]
    peak = max(err)
    burn = [round((e / 100) / (1 - SLO_TARGET), 1) for e in err]
    spent = sum(e / 100 for e in err) / BUDGET_MIN
    free_fault_end = FAULT_START + FAULT_LEN
    free_err = [base["error_pct"] if t < FAULT_START else (hit["error_pct"] if t < free_fault_end else base["error_pct"] + max(0.0, hit["error_pct"] - base["error_pct"]) * max(0.0, 1 - (t - free_fault_end) / rec)) for t in range(TIMELINE)]
    spent_free = sum(e / 100 for e in free_err) / BUDGET_MIN
    held = (100 - hit["error_pct"]) / 100 >= HYP_SUCCESS and hit["p99_ms"] <= HYP_P99_MS
    return {"fault": fault.id, "baseline": {k: base[k] for k in ("error_pct", "p99_ms", "util_max")}, "during": {k: hit[k] for k in ("error_pct", "p99_ms", "util_max")},
            "services": hit["services"], "retry_storm": hit["retry_storm"], "held": held, "aborted_at_min": abort, "peak_error_pct": peak,
            "series": {"minutes": list(range(TIMELINE)), "error_pct": err, "p99_ms": p99, "burn": burn, "fault_start": FAULT_START},
            "budget_spent_pct": round(spent * 100, 2), "budget_spent_without_guard_pct": round(spent_free * 100, 2), "recovery_min": rec}


def candidates(topo: dict[str, Service]) -> list[Fault]:
    f = [Fault("pod_kill", n) for n in topo]
    f += [Fault("latency", "credential-store", 100), Fault("latency", "credential-store", 300), Fault("cpu_stress", "vault-api", 0.3), Fault("partition", "onprem-link"), Fault("az_loss", "a"), Fault("az_loss", "b")]
    return f


def apply_fix(topo: dict[str, Service], fix: str) -> dict[str, Service]:
    t = copy.deepcopy(topo)
    if fix == "breaker_session_cache":
        for d in t["vault-api"].deps:
            if d.name == "session-cache":
                d.breaker, d.retries = True, 0
    elif fix == "cache_second_replica":
        t["session-cache"].azs = ["a", "b"]
    elif fix == "hsm_second_replica":
        t["hsm-agent"].azs = ["dc1", "b"]
    elif fix == "cloud_read_replica":
        t["credential-store"].azs = ["dc1", "dc2", "b"]
    else:
        raise KeyError(fix)
    return t


FIXES = {
    "breaker_session_cache": "Circuit breaker on the session-cache calls and no retries: fail fast to the slower store read instead of holding a worker for 4 tries.",
    "cache_second_replica": "Run a second session-cache replica in another availability zone.",
    "hsm_second_replica": "Run a second, software-backed hsm-agent in the cloud so signing survives losing a data center or the link.",
    "cloud_read_replica": "Add a read replica of credential-store in the cloud so the cloud side survives losing the on-prem link.",
}
