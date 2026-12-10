"""Every verdict and number comes from here. The model only names a suspect; this code decides whether to act on it."""

from __future__ import annotations

import math

from .fleet import FRAME_BUDGET_MS, HANGUP_AFTER_S, LOADS, POOL, POOLS, RECONNECT_S, RTT, RTT_BUDGET_MS, Scenario, Settings, cold_start, frame_ms, max_per_gpu, observed


def unhealthy(sc: Scenario) -> list[str]:
    return [r["id"] for r in observed(sc) if r["p95_frame_ms"] > FRAME_BUDGET_MS * 1.5 or r["error_pct"] > 5]


def gate(sc: Scenario, drain: str) -> dict:
    bad = unhealthy(sc)
    if drain == "none":
        if bad:
            return {"allowed": False, "reason": f"The metrics show {', '.join(bad)} is failing; doing nothing leaves those conversations frozen."}
        return {"allowed": True, "reason": "No pool is failing on frame time or errors. Nothing moves."}
    if drain not in POOL:
        return {"allowed": False, "reason": f"{drain!r} is not a pool in this fleet."}
    if drain not in bad:
        row = next(r for r in observed(sc) if r["id"] == drain)
        return {"allowed": False, "reason": f"Metrics do not confirm it: {drain} renders at {row['p95_frame_ms']} ms with {row['error_pct']}% errors. A log line alone never moves live users."}
    return {"allowed": True, "reason": f"Metrics confirm {drain} is failing."}


def plan(sc: Scenario, drain: str, settings: Settings) -> dict:
    s = settings.checked()
    sick = set(unhealthy(sc)) | {drain}
    targets = {}
    for p in POOLS:
        if p.id in sick:
            continue
        per = min(s.per_gpu, max_per_gpu(p))
        used = math.ceil(sum(x.sessions for x in LOADS if x.pool == p.id) / per)
        idle = max(p.gpus - used, 0)
        warm = min(s.warm_spares, idle) * per
        targets[p.id] = {"warm": warm, "cold": (idle - min(s.warm_spares, idle) + p.spare_quota) * per, "per_gpu": per, "cold_s": cold_start(p, s.weights)["total_s"]}

    moves = []
    for load in (x for x in LOADS if x.pool == drain):
        zone = "eu" if load.geo == "eu" else "us"
        reachable = sorted((p for p in POOLS if p.id in targets and p.zone == zone and RTT[load.geo][p.region] <= RTT_BUDGET_MS), key=lambda p: RTT[load.geo][p.region])
        left = load.sessions
        # every warm slot anywhere in reach beats the nearest cold GPU
        for kind in ("warm", "cold"):
            for p in reachable:
                take = min(left, targets[p.id][kind])
                if not take:
                    continue
                targets[p.id][kind] -= take
                left -= take
                stall = RECONNECT_S if kind == "warm" else round(targets[p.id]["cold_s"] + RECONNECT_S, 1)
                moves.append({"geo": load.geo, "from": drain, "to": p.id, "start": kind, "sessions": take, "stall_s": stall,
                              "rtt_ms": RTT[load.geo][p.region], "frame_ms": frame_ms(p, targets[p.id]["per_gpu"]), "kept": stall <= HANGUP_AFTER_S})
        if left:
            moves.append({"geo": load.geo, "from": drain, "to": "", "start": "none", "sessions": left, "stall_s": None, "rtt_ms": None, "frame_ms": None, "kept": False})

    total = sum(m["sessions"] for m in moves)
    kept = sum(m["sessions"] for m in moves if m["kept"])
    stalls = sorted(t for m in moves for t in [m["stall_s"] if m["stall_s"] is not None else math.inf] * m["sessions"])
    p95 = stalls[math.ceil(0.95 * len(stalls)) - 1] if stalls else 0
    warm_cost = round(sum(min(s.warm_spares, p.gpus) * p.usd_hour for p in POOLS), 2)
    return {"drain": drain, "moves": moves, "affected": total, "kept": kept, "lost": total - kept, "p95_stall_s": None if p95 == math.inf else p95,
            "standby_usd_hour": warm_cost, "per_gpu_capped": {p: t["per_gpu"] for p, t in targets.items() if t["per_gpu"] < s.per_gpu}}


def compare(sc: Scenario, drain: str, settings: Settings) -> list[dict]:
    rows = []
    for name, s in (("No standby, weights from object store", Settings(0, "object-store", settings.per_gpu)),
                    ("No standby, weights cached on the node", Settings(0, "node-nvme-cache", settings.per_gpu)),
                    ("Your settings", settings.checked())):
        r = plan(sc, drain, s)
        rows.append({"name": name, **{k: r[k] for k in ("affected", "kept", "lost", "p95_stall_s", "standby_usd_hour")}})
    return rows
