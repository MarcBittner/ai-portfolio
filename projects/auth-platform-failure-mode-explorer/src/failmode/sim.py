"""Blast-radius simulation: a failure, optional mitigations, per-tenant and per-flow availability."""

from __future__ import annotations

from typing import Any

from .topology import BUDGET_MIN, FLOWS, TENANTS, uses


def _avail(mode: str, fail: float, duration: float) -> float:
    kind, _, arg = mode.partition(":")
    if kind == "hard":
        return 1 - fail
    if kind == "cached":
        return 1.0 if duration <= float(arg) else 1 - fail
    if kind == "partial":
        return 1 - fail * (1 - float(arg))
    return 1.0


def apply(failure: dict[str, Any], mitigations: list[dict[str, Any]]) -> dict[str, Any]:
    f = {"node": failure["node"], "fail": failure["fail"], "duration": failure["duration"],
         "scope": set(failure["scope"]), "modes": {}}
    for m in mitigations:
        for e in m["effects"]:
            k = e["type"]
            if k == "scale_fail":
                f["fail"] *= e["by"]
            elif k == "scale_duration":
                f["duration"] *= e["by"]
            elif k == "isolate":
                f["scope"] &= set(e["tenants"])
            elif k == "set_mode":
                f["modes"][(e["flow"], e["node"])] = e["mode"]
    return f


def simulate(failure: dict[str, Any] | None, mitigations: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    if failure is None:
        return {"failed_pct": 0.0, "duration": 0, "budget_burn_pct": 0.0, "flows": {}, "tenants": {}}
    f = apply(failure, mitigations or [])
    flows: dict[str, list[float]] = {k: [0.0, 0.0] for k in FLOWS}
    tenants: dict[str, dict[str, Any]] = {}
    total_failed = 0.0
    for tid, t in TENANTS.items():
        used = {k: fl for k, fl in FLOWS.items() if uses(t, fl)}
        wsum = sum(fl["weight"] for fl in used.values())
        failed = 0.0
        worst = ("", 1.0)
        for k, fl in used.items():
            a = 1.0
            for node, mode in fl["deps"].items():
                if node != f["node"] or tid not in f["scope"]:
                    continue
                a *= _avail(f["modes"].get((k, node), mode), min(f["fail"], 1.0), f["duration"])
            w = fl["weight"] / wsum
            failed += w * (1 - a)
            flows[k][0] += t["share"] * w * a
            flows[k][1] += t["share"] * w
            if a < worst[1]:
                worst = (k, a)
        total_failed += t["share"] * failed
        tenants[tid] = {"label": t["label"], "failed_pct": round(failed * 100, 1),
                        "status": "down" if failed > 0.3 else "degraded" if failed > 0.005 else "ok",
                        "worst_flow": worst[0] if worst[1] < 0.995 else None}
    burn = total_failed * f["duration"]
    return {
        "failed_pct": round(total_failed * 100, 2),
        "duration": round(f["duration"], 1),
        "budget_burn_min": round(burn, 2),
        "budget_burn_pct": round(burn / BUDGET_MIN * 100, 1),
        "tenants_affected": sum(1 for t in tenants.values() if t["status"] != "ok"),
        "flows": {k: round(a / w * 100, 1) if w else 100.0 for k, (a, w) in flows.items()},
        "tenants": tenants,
    }
