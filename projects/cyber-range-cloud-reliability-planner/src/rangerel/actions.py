"""Mutating actions. Each is a proposal with computed pre-checks; execution needs a recorded approval
and is simulated against the synthetic telemetry (a wrong action leaves the incident unchanged)."""

from __future__ import annotations

from statistics import mean
from typing import Any

from .telemetry import SLO_SPINUP_MIN, Incident, N, build

CATALOG: dict[str, dict[str, Any]] = {
    "rollback_image": {"title": "Pin the range pool to the previous golden image", "fixes": {"bad_image"},
                       "change": "range-pool image: {to} -> {from}  (new ranges only; running ranges untouched)"},
    "raise_quota": {"title": "Request a vCPU quota increase from 1,200 to 1,800", "fixes": {"quota_exhausted"},
                    "change": "quota vcpu[region]: 1200 -> 1800 (account cap 2400); provider ticket opened"},
    "stagger_cohort": {"title": "Stagger the largest exercise cohort into waves of 8", "fixes": {"quota_exhausted"},
                       "change": "cohort exercise-cohort-7: 60 ranges at once -> 8 per wave, next wave when 80% ready"},
    "failover_zone": {"title": "Stop placing new ranges in the failing zone", "fixes": {"provider_outage"},
                      "change": "placement zones: [a, b, c] -> [a, b]; ranges already running in c stay"},
    "reapply_terraform": {"title": "Reapply the declared Terraform for the cloud", "fixes": {"config_drift"},
                          "change": "launch template range-launch-template: running -> git (warm_pool_size=12); plan: 1 to change"},
    "tune_alert": {"title": "Raise the teardown backlog alert to 60 for 10 min", "fixes": {"noisy_alert"},
                   "change": "ExpiredRangesNotTornDown: > 25 for 3 m  ->  > 60 for 10 m"},
}


def _region(inc: Incident) -> str:
    return inc.alert["region"]


def _stats(inc: Incident, metric: str, region: str | None = None) -> tuple[float, float]:
    s = inc.series[(metric, region or _region(inc))]
    return mean(s[5:45]), max(s[max(0, inc.alert["fired_at"] - 30):])


def checks(inc: Incident, action: str) -> list[dict[str, Any]]:
    fire = inc.alert["fired_at"]
    region = _region(inc)
    if action == "rollback_image":
        recent = [d for d in inc.deploys if fire - 30 <= d["t"] <= fire and d["region"] == region]
        d = recent[0] if recent else None
        return [
            {"text": f"an image release reached {d['region']} at {inc.clock(d['t'])}" if d else "no image release in the 30 minutes before the alert", "ok": d is not None},
            {"text": f"previous image {d['from']} is retained" if d else "no previous image to return to", "ok": d is not None},
            {"text": "the release carried no network or schema change", "ok": bool(d) and not d["migration"]},
        ]
    if action == "raise_quota":
        b, p = _stats(inc, "api_s")
        return [
            {"text": f"cloud API p95 is {p / b:.1f}x baseline (a quota request is safe below 3x)", "ok": p < 3 * b},
            {"text": "1,800 vCPU is inside the 2,400 account cap", "ok": True},
        ]
    if action == "stagger_cohort":
        n = sum(1 for lg in inc.logs if "cohort" in lg["msg"])
        return [{"text": "one exercise cohort dominates the demand" if n else "no single cohort stands out in the logs", "ok": n > 0}]
    if action == "failover_zone":
        b, _ = _stats(inc, "zones_up")
        low = min(inc.series[("zones_up", region)][max(0, fire - 30):])
        return [
            {"text": f"a placement zone is failing ({low:.0f} of {b:.0f} up)", "ok": low < b},
            {"text": f"capacity remains ({low:.0f} of {b:.0f} zones, 2 needed)", "ok": low >= 2},
        ]
    if action == "reapply_terraform":
        diff = inc.config.get(region, [])
        return [
            {"text": f"running config differs from Terraform in {region}" if diff else f"running config already matches Terraform in {region}", "ok": bool(diff)},
            {"text": "the declared config is the reviewed one in git (commit 4e7a1c2)", "ok": True},
        ]
    if action == "tune_alert":
        _, sp = _stats(inc, "spinup_min")
        _, ep = _stats(inc, "fail_pct")
        return [{"text": f"trainee-facing signals stay inside the objective (spin-up p95 peak {sp:.1f} min, failures {ep:.2f}%)",
                 "ok": sp < SLO_SPINUP_MIN and ep < 1.0}]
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
        return {"effect": "no_page", "simulated": True,
                "text": f"With the new rule the same teardown backlog (peak {max(s):.0f} ranges) would not have paged.", "after": None}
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
