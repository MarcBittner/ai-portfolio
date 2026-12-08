"""Experiment catalogue: ranking, fix suggestions and what-if re-runs on top of the simulator."""

from __future__ import annotations

from . import sim

PEOPLE_FREE_TARGET = {"onprem-link": "link between the cloud and the on-premises data centers"}


def fault_by_id(fid: str) -> sim.Fault:
    for f in sim.candidates(sim.topology()):
        if f.id == fid:
            return f
    raise KeyError(fid)


def parse_fixes(raw: str) -> list[str]:
    out = [x for x in raw.split(",") if x]
    for x in out:
        if x not in sim.FIXES:
            raise KeyError(x)
    return list(dict.fromkeys(out))


def topo_with(fixes: list[str]) -> dict[str, sim.Service]:
    t = sim.topology()
    for f in fixes:
        t = sim.apply_fix(t, f)
    return t


def _score(r: dict) -> float:
    return r["during"]["error_pct"] + r["during"]["p99_ms"] / 10


def run(fid: str, fixes: list[str] | None = None, guard: bool = True) -> dict:
    fixes = fixes or []
    fault = fault_by_id(fid)
    r = sim.run(topo_with(fixes), fault, guard)
    r["applied_fixes"] = fixes
    r["suggested_fixes"] = suggest(fault, fixes, r)
    r["id"] = fid
    return r


def suggest(fault: sim.Fault, applied: list[str], current: dict) -> list[dict]:
    if current["held"]:
        return []
    out = []
    for k, text in sim.FIXES.items():
        if k in applied:
            continue
        r = sim.run(topo_with([*applied, k]), fault)
        if _score(r) < _score(current) - 1:
            out.append({"id": k, "text": text, "error_pct_after": r["during"]["error_pct"], "p99_ms_after": r["during"]["p99_ms"], "held_after": r["held"]})
    return sorted(out, key=lambda x: _score({"during": {"error_pct": x["error_pct_after"], "p99_ms": x["p99_ms_after"]}}))


def ranked(fixes: list[str] | None = None) -> list[dict]:
    rows = []
    for f in sim.candidates(sim.topology()):
        r = sim.run(topo_with(fixes or []), f)
        rows.append({"id": f.id, "kind": f.kind, "target": f.target, "value": f.value, "held": r["held"], "error_pct": r["during"]["error_pct"], "p99_ms": r["during"]["p99_ms"],
                     "budget_spent_pct": r["budget_spent_pct"], "retry_storm": r["retry_storm"]})
    return sorted(rows, key=lambda x: (x["held"], -x["budget_spent_pct"], -x["p99_ms"]))
