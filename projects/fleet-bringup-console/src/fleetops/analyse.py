"""Deterministic analysis: every number and every root-cause group comes from here, never from the model."""

import math
from collections import defaultdict

from fleetops.fleet import STAGES, Fleet

SLO_TTR_MIN = 300
SLO_TARGET = 0.9
MIN_SERVERS = 3
MIN_RATE = 0.75
SLOW_FACTOR = 1.5
ATTRS = ["bmc_fw", "image", "rack", "cls"]


def _p95(xs: list[int]) -> int:
    xs = sorted(xs)
    return xs[max(0, math.ceil(0.95 * len(xs)) - 1)] if xs else 0


def _attempted(s, stage: str) -> bool:
    return any(a["stage"] == stage or stage in a["minutes"] for a in s.attempts)


def ttr(s) -> int | None:
    return sum(sum(a["minutes"].values()) for a in s.attempts) if s.state == "ready" else None


def metrics(fleet: Fleet, fixed: set[str] | None = None) -> dict:
    """`fixed`: server ids whose failures a (simulated) change removes."""
    fixed = fixed or set()
    n = len(fleet.servers)
    first_ok = sum(1 for s in fleet.servers if s.attempts[0]["error"] is None or s.id in fixed)
    times = [t for s in fleet.servers if (t := ttr(s)) is not None]
    within = sum(1 for t in times if t <= SLO_TTR_MIN)
    wasted = sum(sum(a["minutes"].values()) for s in fleet.servers if s.id not in fixed
                 for a in s.attempts if a["error"])
    funnel = []
    for st in STAGES:
        exp = [s for s in fleet.servers if _attempted(s, st)]
        fail = sum(1 for s in exp for a in s.attempts if a["stage"] == st)
        funnel.append({"stage": st, "servers": len(exp), "failed_attempts": fail})
    stuck = [s.id for s in fleet.servers if s.state == "stuck" and s.id not in fixed]
    return {"servers": n, "ready": sum(1 for s in fleet.servers if s.state == "ready" or s.id in fixed),
            "stuck": len(stuck), "first_attempt_ok": first_ok,
            "first_attempt_pct": round(100 * first_ok / n, 1),
            "ttr_p95_min": _p95(times), "ttr_within_slo": within,
            "slo_attainment_pct": round(100 * within / n, 1),
            "slo": f"p95 time to ready <= {SLO_TTR_MIN} min, {int(SLO_TARGET * 100)}% of servers",
            "wasted_minutes": wasted, "funnel": funnel}


def _attr(s, attr: str) -> str:
    return getattr(s, attr)


def _failure_groups(fleet: Fleet) -> list[dict]:
    fails: dict[tuple[str, str], dict[str, int]] = defaultdict(dict)
    for s in fleet.servers:
        for a in s.attempts:
            if a["error"]:
                key = (a["error"], a["stage"])
                fails[key][s.id] = fails[key].get(s.id, 0) + 1
    out = []
    for (err, stage), per in sorted(fails.items()):
        exposed = [s for s in fleet.servers if _attempted(s, stage)]
        best = None
        for attr in ATTRS:
            for val in sorted({_attr(s, attr) for s in exposed}):
                grp = [s for s in exposed if _attr(s, attr) == val]
                hit = [s.id for s in grp if s.id in per]
                if len(hit) < MIN_SERVERS:
                    continue
                rate = len(hit) / len(grp)
                if rate >= MIN_RATE and (best is None or (rate, len(hit)) > best[0]):
                    best = ((rate, len(hit)), attr, val, hit, len(grp))
        if best:
            (rate, _), attr, val, hit, total = best
            out.append({"error": err, "stage": stage, "attr": attr, "value": val, "servers": sorted(hit),
                        "exposed": total, "rate": round(rate, 3),
                        "attempts": sum(per[i] for i in hit)})
            per = {k: v for k, v in per.items() if k not in hit}
        for sid, cnt in sorted(per.items()):
            if cnt >= MIN_SERVERS:
                out.append({"error": err, "stage": stage, "attr": "server", "value": sid, "servers": [sid],
                            "exposed": 1, "rate": 1.0, "attempts": cnt})
    return out


def _slow_burnin(fleet: Fleet) -> list[dict]:
    by: dict[str, list[int]] = defaultdict(list)
    for s in fleet.servers:
        for a in s.attempts:
            if a["error"] is None:
                by[s.burnin_profile].append(a["minutes"]["burnin"])
    if len(by) < 2:
        return []
    med = {p: sorted(v)[len(v) // 2] for p, v in by.items()}
    base = min(med.values())
    out = []
    for prof, m in sorted(med.items()):
        if m >= SLOW_FACTOR * base and len(by[prof]) >= MIN_SERVERS:
            srv = sorted(s.id for s in fleet.servers if s.burnin_profile == prof)
            out.append({"error": "SLOW_BURNIN", "stage": "burnin", "attr": "burnin_profile", "value": prof,
                        "servers": srv, "exposed": len(srv), "rate": 1.0, "attempts": len(by[prof]),
                        "median_min": m, "baseline_min": base})
    return out


def findings(fleet: Fleet) -> list[dict]:
    fs = _failure_groups(fleet) + _slow_burnin(fleet)
    order = {st: i for i, st in enumerate(STAGES)}
    fs.sort(key=lambda f: (order[f["stage"]], f["error"], f["value"]))
    for f in fs:
        f["id"] = f"{f['error']}:{f['attr']}={f['value']}".lower()
        if f["error"] == "SLOW_BURNIN":
            f["wasted_minutes"] = (f["median_min"] - f["baseline_min"]) * len(f["servers"])
        else:
            f["wasted_minutes"] = sum(
                sum(a["minutes"].values()) for i in f["servers"] for a in fleet.by_id(i).attempts
                if a["error"] == f["error"])
    return fs


def transient(fleet: Fleet, fs: list[dict]) -> int:
    explained = {i for f in fs if f["error"] != "SLOW_BURNIN" for i in f["servers"]}
    return sum(1 for s in fleet.servers if s.id not in explained and any(a["error"] for a in s.attempts))
