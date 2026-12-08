"""Replay a day of kernel demand against a pool policy. Pure and deterministic."""

import math
from functools import lru_cache
from typing import NamedTuple

from kpool import traces

NODE_MB = 14000
NODE_USD_HOUR = 0.77
MAX_NODES = 24
COLD_S, WARM_S = 30, 2
REFILL_PER_MIN = 3

BOUNDS = {"idle_ttl_min": (1, 60), "warm_pool": (0, 10), "mem_limit_mb": (256, 4096)}
GRID_TTL = (2, 5, 10, 15, 20, 30, 45, 60)
GRID_WARM = (0, 1, 2, 4, 6, 8)
GRID_MEM = (512, 1024, 2048, 3072, 4096)
TODAY = {"idle_ttl_min": 60, "warm_pool": 0, "mem_limit_mb": 4096}

SLO = {"fast_start_pct_min": 80.0, "oom_pct_max": 2.0, "state_loss_per_session_max": 0.35, "waits_max": 0}


class Policy(NamedTuple):
    idle_ttl_min: int
    warm_pool: int
    mem_limit_mb: int

    def d(self) -> dict:
        return self._asdict()


def clamp(p: dict) -> Policy:
    return Policy(*(max(BOUNDS[k][0], min(BOUNDS[k][1], int(p[k]))) for k in Policy._fields))


def run(trace: str, policy: Policy) -> dict:
    sessions = traces.generate(trace)
    ttl, warm_max, limit = policy
    live = [0] * 1441
    starts: list[tuple[int, str]] = []
    ooms = losses = 0

    def close(a: int, b: int) -> None:
        live[a] += 1
        live[min(b, 1440)] -= 1

    for s in sessions:
        acts = s["acts"]
        k0 = last = acts[0]
        starts.append((k0, "start"))
        for i, a in enumerate(acts[1:], 1):
            if a - last > ttl:
                close(k0, last + ttl)
                k0 = a
                losses += 1
                starts.append((a, "restart"))
            last = a
            if i == s["spike_idx"] and s["spike_mb"] > limit:
                ooms += 1
                close(k0, a + 1)
                k0 = a
                losses += 1
                starts.append((a, "oom-restart"))
        close(k0, last + ttl)

    n_live, running = [], 0
    for m in range(1440):
        running += live[m]
        n_live.append(running)
    reserved = [(n + warm_max) * limit for n in n_live]
    nodes = [max(1, math.ceil(r / NODE_MB)) for r in reserved]
    cost = math.fsum(n * NODE_USD_HOUR / 60 for n in nodes)
    waits = sum(1 for t, _ in starts if nodes[min(t, 1439)] > MAX_NODES)

    warm, prev, fast, lat = warm_max, 0, 0, []
    for t, _ in sorted(starts):
        warm = min(warm_max, warm + (t - prev) * REFILL_PER_MIN)
        prev = t
        if warm > 0:
            warm -= 1
            fast += 1
            lat.append(WARM_S)
        else:
            lat.append(COLD_S)
    lat.sort()
    n = len(sessions)
    return {"cost_usd": round(cost, 2), "peak_nodes": max(nodes), "fast_start_pct": round(100 * fast / len(lat), 1),
            "p95_start_s": lat[min(len(lat) - 1, math.ceil(0.95 * len(lat)) - 1)], "starts": len(lat),
            "oom_kills": ooms, "oom_pct": round(100 * ooms / n, 1), "state_losses": losses,
            "state_loss_per_session": round(losses / n, 2), "waits": waits, "sessions": n}


def violations(m: dict) -> list[str]:
    v = []
    if m["fast_start_pct"] < SLO["fast_start_pct_min"]:
        v.append(f"only {m['fast_start_pct']}% of starts under 5 s (need {SLO['fast_start_pct_min']:.0f}%)")
    if m["oom_pct"] > SLO["oom_pct_max"]:
        v.append(f"{m['oom_pct']}% of sessions OOM-killed (max {SLO['oom_pct_max']}%)")
    if m["state_loss_per_session"] > SLO["state_loss_per_session_max"]:
        v.append(f"{m['state_loss_per_session']} state losses per session (max {SLO['state_loss_per_session_max']})")
    if m["waits"] > SLO["waits_max"]:
        v.append(f"{m['waits']} starts waited for capacity (max {SLO['waits_max']})")
    return v


def evaluate(trace: str, policy: Policy) -> dict:
    m = run(trace, policy)
    v = violations(m)
    return {"policy": policy.d(), "metrics": m, "violations": v, "meets_slo": not v}


@lru_cache(maxsize=8)
def optimum(trace: str) -> dict:
    best = None
    for t in GRID_TTL:
        for w in GRID_WARM:
            for mem in GRID_MEM:
                e = evaluate(trace, Policy(t, w, mem))
                if e["meets_slo"] and (best is None or e["metrics"]["cost_usd"] < best["metrics"]["cost_usd"]):
                    best = e
    return best
