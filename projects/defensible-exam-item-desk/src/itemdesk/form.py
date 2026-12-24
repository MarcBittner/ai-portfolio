"""The least work that fills an exam form on its blueprint."""
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from .items import LEVELS, InputError, Report

DEFAULT_MINUTES = {"clean": 0, "confirm": 5, "rekey": 5, "edit": 15, "rewrite": 45, "new": 90}


def solve(cost, rows, low, high, top):
    if not rows:
        return None
    n = len(cost)
    got = milp(cost, constraints=LinearConstraint(np.array(rows, dtype=float), low, high), integrality=np.ones(n), bounds=Bounds(0, top),
               options={"time_limit": 5, "mip_rel_gap": 0})
    return None if got.status != 0 or got.x is None else np.round(got.x).astype(int)


def plan(reports: list[Report], pairs: list[dict], need: dict[str, int], least: dict[str, int], minutes: dict[str, int],
         hours: float, out: set[str]) -> dict:
    size = sum(need.values())
    if size == 0:
        raise InputError("The blueprint asks for no items")
    if sum(least.values()) > size:
        raise InputError(f"The blueprint asks for {size} items, but the levels alone need {sum(least.values())}")
    pool = [r for r in reports if r.item.id not in out and need.get(r.item.domain, 0)]
    slots = [(d, v) for d in need if need[d] for v in LEVELS]
    cells = [("item", r) for r in pool] + [("new", s) for s in slots]

    def cell(c):
        return (c[1].item.domain, c[1].counts_as) if c[0] == "item" else c[1]
    cost = [minutes[c[1].state if c[0] == "item" else "new"] for c in cells]
    # With equal minutes the earlier item in the batch wins, so the advice does not jump about.
    nudged = np.array([m + min(k, len(pool)) * 1e-4 for k, m in enumerate(cost)])
    top = np.array([1 if c[0] == "item" else size for c in cells], dtype=float)
    where = {r.item.id: k for k, r in enumerate(pool)}
    apart = [[1.0 if k in (where[p["a"]], where[p["b"]]) else 0.0 for k in range(len(cells))] for p in pairs if p["a"] in where and p["b"] in where]
    domains = [[1.0 if cell(c)[0] == d else 0.0 for c in cells] for d in need]
    levels = [[1.0 if cell(c)[1] == v else 0.0 for c in cells] for v in least]
    x = solve(nudged, domains + levels + apart, [*need.values(), *least.values(), *[0] * len(apart)],
              [*need.values(), *[np.inf] * len(levels), *[1] * len(apart)], top)
    if x is None:
        raise InputError("No plan was found in 5 seconds. Try a smaller batch")
    picked, new = [], []
    for k, c in enumerate(cells):
        if x[k] and c[0] == "item":
            picked.append({"id": c[1].item.id, "state": c[1].state, "minutes": cost[k], "domain": c[1].item.domain, "level": c[1].counts_as})
        elif x[k]:
            new += [{"id": "", "state": "new", "minutes": cost[k], "domain": c[1][0], "level": c[1][1]}] * int(x[k])
    work = sorted([w for w in picked + new if w["state"] != "clean"], key=lambda w: w["minutes"])
    spent, limit = 0, hours * 60
    for w in work:
        spent += w["minutes"]
        w["by"] = spent
        w["fits"] = spent <= limit + 1e-9
    total = spent
    ready = sum(1 for w in picked if w["state"] == "clean")
    keys = {r.item.id: r.item.key for r in pool}
    spread = {a: sum(keys[w["id"]] == a for w in picked) for a in "ABCD"}
    left = [w for w in work if not w["fits"]]
    return {"size": size, "ready": ready, "minutes": total, "limit": limit, "reachable": total <= limit + 1e-9, "work": work,
            "picked": [w["id"] for w in picked], "new": len(new), "keys": spread,
            "short": [f"{w['id'] or 'a new item'} ({w['domain']}, {w['level']})" for w in left],
            "domains": [{"name": d, "need": n, "ready": sum(1 for w in picked if w["domain"] == d and w["state"] == "clean"),
                         "pool": sum(1 for r in reports if r.item.domain == d)} for d, n in need.items()],
            "levels": [{"name": v, "need": n, "have": sum(1 for w in picked + new if w["level"] == v)} for v, n in least.items()],
            "strays": sorted({r.item.domain for r in reports} - {d for d in need if need[d]})}
