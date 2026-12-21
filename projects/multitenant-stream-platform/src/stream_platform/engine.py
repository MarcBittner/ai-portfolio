from __future__ import annotations

import copy
import random
from dataclasses import dataclass, field

WINDOW = 10
LATENESS = 5


@dataclass
class State:
    offset: int = 0
    max_ts: int = 0
    windows: dict = field(default_factory=dict)
    fired: set = field(default_factory=set)
    late: int = 0


def make_events(seed: int, n: int = 400, tenants=("orders", "live-bids", "ml-features")):
    rnd = random.Random(seed)
    out = []
    for i in range(n):
        base = i // 4
        jitter = rnd.choice([0, 0, 0, 0, 1, 2, 3, 8, 14]) if i % 7 else 0
        out.append({"offset": i, "tenant": tenants[i % len(tenants)], "key": f"k{rnd.randrange(3)}", "ts": max(0, base - jitter), "value": rnd.randrange(1, 10)})
    return out


def _step(st: State, ev: dict, sink: dict, stats: dict) -> None:
    ws = ev["ts"] - ev["ts"] % WINDOW
    wk = (ev["tenant"], ev["key"], ws)
    if ws + WINDOW <= st.max_ts - LATENESS:
        st.late += 1
    else:
        c = st.windows.setdefault(wk, [0, 0])
        c[0] += 1
        c[1] += ev["value"]
    st.max_ts = max(st.max_ts, ev["ts"])
    wm = st.max_ts - LATENESS
    for k in sorted(k for k in st.windows if k[2] + WINDOW <= wm and k not in st.fired):
        st.fired.add(k)
        if k in sink:
            stats["duplicates_suppressed"] += 1
        sink[k] = tuple(st.windows[k])
    st.offset = ev["offset"] + 1


def run(events: list[dict], checkpoint_every: int = 50, crash_at: int | None = None) -> dict:
    st, ckpt = State(), (State(), 0)
    sink: dict = {}
    stats = {"checkpoints": 0, "restores": 0, "replayed": 0, "duplicates_suppressed": 0}
    crashed = False
    i = 0
    while i < len(events):
        if crash_at is not None and not crashed and i == crash_at:
            crashed = True
            st = copy.deepcopy(ckpt[0])
            stats["restores"] += 1
            stats["replayed"] = i - st.offset
            i = st.offset
            continue
        _step(st, events[i], sink, stats)
        i += 1
        if i % checkpoint_every == 0:
            ckpt = (copy.deepcopy(st), i)
            stats["checkpoints"] += 1
    return {"results": {"|".join(map(str, k)): list(v) for k, v in sorted(sink.items())}, "late_dropped": st.late, "watermark": st.max_ts - LATENESS, "open_windows": len([k for k in st.windows if k not in st.fired]), **stats}


def recovery_demo(seed: int = 7, crash_at: int = 230, checkpoint_every: int = 50) -> dict:
    ev = make_events(seed)
    clean = run(ev, checkpoint_every)
    crashed = run(ev, checkpoint_every, crash_at)
    return {
        "events": len(ev),
        "crash_at": crash_at,
        "checkpoint_every": checkpoint_every,
        "identical": clean["results"] == crashed["results"] and clean["late_dropped"] == crashed["late_dropped"],
        "clean": {k: v for k, v in clean.items() if k != "results"},
        "crashed": {k: v for k, v in crashed.items() if k != "results"},
        "windows": len(crashed["results"]),
        "sample": dict(list(crashed["results"].items())[:6]),
    }


TENANTS = {"orders": {"rate": 40, "quota": 50}, "live-bids": {"rate": 60, "quota": 70}, "ml-features": {"rate": 30, "quota": 30}}
CAPACITY = 150
TICKS = 60
SLO_TICKS = 3
SLO_TARGET = 0.99


def capacity_sim(burst: int = 400, isolation: bool = True) -> dict:
    queues = {t: [] for t in TENANTS}
    lat = {t: [] for t in TENANTS}
    lag_max = dict.fromkeys(TENANTS, 0)
    fifo: list[tuple[str, int]] = []
    first_breach: dict[str, int] = {}
    for tick in range(TICKS):
        for t, c in TENANTS.items():
            n = burst if t == "ml-features" and 10 <= tick < 20 else c["rate"]
            if isolation:
                queues[t].extend([tick] * n)
            else:
                fifo.extend([(t, tick)] * n)
        done: list[tuple[str, int]] = []
        if isolation:
            spare = CAPACITY
            for t, c in TENANTS.items():
                take = min(c["quota"], len(queues[t]))
                done += [(t, queues[t].pop(0)) for _ in range(take)]
                spare -= take
            for t in sorted(TENANTS, key=lambda x: -len(queues[x])):
                take = min(spare, len(queues[t]))
                done += [(t, queues[t].pop(0)) for _ in range(take)]
                spare -= take
        else:
            done, fifo = fifo[:CAPACITY], fifo[CAPACITY:]
        for t, at in done:
            lat[t].append(tick - at)
            if tick - at > SLO_TICKS:
                first_breach.setdefault(t, tick)
        for t in TENANTS:
            backlog = len(queues[t]) if isolation else sum(1 for x in fifo if x[0] == t)
            lag_max[t] = max(lag_max[t], backlog)
    rows = []
    for t in TENANTS:
        ls = sorted(lat[t])
        bad = sum(1 for x in ls if x > SLO_TICKS) / len(ls)
        burn = bad / (1 - SLO_TARGET)
        rows.append({"tenant": t, "processed": len(ls), "p99_ticks": ls[int(len(ls) * 0.99) - 1], "slo_bad_pct": round(bad * 100, 1), "burn_rate": round(burn, 1), "max_backlog": lag_max[t], "page": burn >= 2})
    paged = [r["tenant"] for r in rows if r["page"]]
    timeline = []
    for t in paged:
        timeline.append({"tick": first_breach[t], "event": f"{t}: first event over the {SLO_TICKS}-tick freshness target"})
        timeline.append({"tick": first_breach[t] + 1, "event": f"{t}: burn-rate alert fires (page)"})
    timeline.sort(key=lambda x: x["tick"])
    if paged:
        top = max(rows, key=lambda r: r["max_backlog"])
        cause = "ml-features" if isolation else "shared queue"
        timeline.append({"tick": 20, "event": f"burst from ml-features ends; largest backlog is {top['tenant']} ({top['max_backlog']} events); cause: {cause}"})
    return {"isolation": isolation, "burst_per_tick": burst, "capacity": CAPACITY, "slo": f"{int(SLO_TARGET * 100)}% of events within {SLO_TICKS} ticks", "tenants": rows, "paged": paged, "timeline": timeline}
