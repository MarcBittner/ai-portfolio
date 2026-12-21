"""Duty 1: operational reliability scorecard: recoverability checks, SLO burn, deploy health."""
from __future__ import annotations

from .fleet import DAYS, PIPELINE, WORKLOADS, series

MONTH_MIN = 30 * 24 * 60


def budget_minutes(slo: float) -> float:
    return round(MONTH_MIN * (100 - slo) / 100, 1)


def burn_rate(err_pct: float, slo: float) -> float:
    return round(err_pct / (100 - slo), 2)


def recoverability(w: dict) -> list[str]:
    gaps = []
    if w["replicas"] < 2:
        gaps.append("single replica: a node drain takes it down")
    if not w["pdb"]:
        gaps.append("no PodDisruptionBudget: upgrades can evict every pod at once")
    if not w["probes"]:
        gaps.append("no readiness/liveness probes: a hung agent keeps receiving traffic")
    if not w["rollback_rev"]:
        gaps.append("no retained rollout revision: rollback means a rebuild")
    if w["mem_pct"] >= 85:
        gaps.append(f"memory at {w['mem_pct']}% of limit: OOM kill risk")
    return gaps


def deploy_health(wid: str) -> dict:
    p = next(x for x in PIPELINE if x["id"] == wid)
    bad = sum(1 for s in p["last_deploys"] if s != "ok")
    return {"last_deploys": p["last_deploys"], "change_failure_pct": round(100 * bad / len(p["last_deploys"])), "mean_min": p["mean_min"]}


def scorecard() -> list[dict]:
    rows = []
    for w in WORKLOADS:
        s = series(w["id"])
        err7 = sum(s["error_pct"][-7:]) / 7
        burn = burn_rate(err7, w["slo"])
        gaps = recoverability(w)
        dep = deploy_health(w["id"])
        score = 100 - min(40, int(burn * 12)) - 10 * len(gaps) - (dep["change_failure_pct"] // 5)
        status = "red" if score < 65 else "amber" if score < 85 else "green"
        rows.append({"id": w["id"], "kind": w["kind"], "slo": w["slo"], "error_pct_7d": round(err7, 3), "burn_rate": burn,
                     "budget_min_month": budget_minutes(w["slo"]), "gaps": gaps, "deploys": dep, "score": max(score, 0), "status": status, "restarts_7d": w["restarts_7d"]})
    return sorted(rows, key=lambda r: r["score"])


def summary() -> dict:
    rows = scorecard()
    return {"days": DAYS, "red": sum(r["status"] == "red" for r in rows), "amber": sum(r["status"] == "amber" for r in rows),
            "green": sum(r["status"] == "green" for r in rows), "rows": rows}
