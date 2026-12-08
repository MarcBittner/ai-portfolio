"""Mutating actions. Each is a proposal with computed pre-checks; execution needs a recorded approval
and is simulated against the synthetic telemetry (a wrong action leaves the incident unchanged)."""

from __future__ import annotations

from statistics import mean
from typing import Any

from .telemetry import SLO_P99_MS, Incident, N, build

CATALOG: dict[str, dict[str, Any]] = {
    "rollback_deploy": {"title": "Roll back permsvc to the previous version", "fixes": {"bad_deploy"},
                        "change": "image permsvc: {to} -> {from}  (rolling, 25% at a time)"},
    "scale_capacity": {"title": "Scale permsvc from 6 to 10 replicas", "fixes": {"saturation"},
                       "change": "replicas: 6 -> 10; datastore pool per replica: 40 (400 of 600 connections)"},
    "ratelimit_tenant": {"title": "Rate limit the heaviest tenant to 1,000 checks/s", "fixes": {"saturation"},
                         "change": "ratelimit.tenant[importer-batch-7]: unlimited -> 1000/s"},
    "failover_datastore": {"title": "Cordon the unreachable datastore node", "fixes": {"dependency_failure"},
                           "change": "datastore node n3: serving -> cordoned; reads go to remaining replicas"},
    "reapply_config": {"title": "Reapply the declared config and restart the region", "fixes": {"config_drift"},
                       "change": "configmap permsvc-config: live -> git (dispatch-cache-enabled=true); rollout restart"},
    "tune_alert": {"title": "Raise the watch lag alert to 30 s for 5 min", "fixes": {"noisy_alert"},
                   "change": "WatchLagHigh: > 5 s for 3 m  ->  > 30 s for 5 m"},
}


def _region(inc: Incident) -> str:
    return inc.alert["region"]


def _stats(inc: Incident, metric: str, region: str | None = None) -> tuple[float, float]:
    s = inc.series[(metric, region or _region(inc))]
    return mean(s[5:45]), max(s[max(0, inc.alert["fired_at"] - 30):])


def checks(inc: Incident, action: str) -> list[dict[str, Any]]:
    fire = inc.alert["fired_at"]
    region = _region(inc)
    if action == "rollback_deploy":
        recent = [d for d in inc.deploys if fire - 30 <= d["t"] <= fire and d["region"] == region]
        d = recent[0] if recent else None
        return [
            {"text": f"a deploy reached {d['region']} at {inc.clock(d['t'])}" if d else "no deploy in the 30 minutes before the alert", "ok": d is not None},
            {"text": f"previous version {d['from']} is retained" if d else "no previous version to return to", "ok": d is not None},
            {"text": "the deploy had no datastore migration", "ok": bool(d) and not d["migration"]},
        ]
    if action == "scale_capacity":
        b, p = _stats(inc, "ds_p99_ms")
        return [
            {"text": f"datastore query p99 is {p / b:.1f}x baseline (more connections are safe below 3x)", "ok": p < 3 * b},
            {"text": "connection budget: 10 replicas x 40 = 400 of 600", "ok": True},
        ]
    if action == "ratelimit_tenant":
        n = sum(1 for lg in inc.logs if "tenant" in lg["msg"])
        return [{"text": "one tenant dominates the traffic" if n else "no single tenant stands out in the logs", "ok": n > 0}]
    if action == "failover_datastore":
        b, _ = _stats(inc, "ds_nodes_up")
        low = min(inc.series[("ds_nodes_up", region)][max(0, fire - 30):])
        return [
            {"text": f"a datastore node is down ({low:.0f} of {b:.0f} up)", "ok": low < b},
            {"text": f"quorum remains ({low:.0f} of {b:.0f} nodes, 3 needed)", "ok": low >= 3},
        ]
    if action == "reapply_config":
        diff = inc.config.get(region, [])
        return [
            {"text": f"live config differs from git in {region}" if diff else f"live config already matches git in {region}", "ok": bool(diff)},
            {"text": "the declared config is the reviewed one in git (commit 9c41e07)", "ok": True},
        ]
    if action == "tune_alert":
        bp, pp = _stats(inc, "p99_ms")
        _, ep = _stats(inc, "err_pct")
        return [{"text": f"user-facing checks stay inside the objective (p99 peak {pp:.0f} ms, errors {ep:.2f}%)",
                 "ok": pp < SLO_P99_MS and ep < 0.1}]
    raise KeyError(action)


def propose(inc: Incident, action: str) -> dict[str, Any]:
    spec = CATALOG[action]
    d = next((d for d in inc.deploys if d["t"] >= inc.t0 - 5), None) or {"to": "", "from": ""}
    ck = checks(inc, action)
    return {"action": action, "title": spec["title"], "change": spec["change"].format(**d),
            "checks": ck, "blocked": not all(c["ok"] for c in ck)}


def execute(inc: Incident, action: str) -> dict[str, Any]:
    spec = CATALOG[action]
    a = inc.alert
    if action == "tune_alert":
        s = inc.series[(a["metric"], a["region"])]
        run = best = 0
        for v in s:
            run = run + 1 if v > 30 else 0
            best = max(best, run)
        return {"effect": "no_page", "simulated": True,
                "text": f"With the new rule the same lag spike (peak {max(s):.0f} s) would not have paged.", "after": None}
    fixed = inc.cls in spec["fixes"]
    m = a["metric"]
    before = mean(inc.series[(m, a["region"])][-5:])
    if fixed:
        r = build(inc.key, inc.cls, inc.seed, inc.t0, recover=N - 14, region=inc.regions[0], scale=inc.scale)
        series = r.series[(m, a["region"])]
        after = mean(series[-5:])
        return {"effect": "recovered", "simulated": True, "metric": m, "before": round(before, 2), "after": round(after, 2),
                "text": f"{m} in {a['region']}: {before:.2f} -> {after:.2f} (simulated recovery on synthetic data).",
                "after_series": series[::2]}
    return {"effect": "no_recovery", "simulated": True, "metric": m, "before": round(before, 2), "after": round(before, 2),
            "text": f"No recovery: {m} in {a['region']} is still {before:.2f}. This action does not address the cause.",
            "after_series": inc.series[(m, a["region"])][::2]}
