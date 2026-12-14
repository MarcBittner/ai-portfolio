"""Recoverability from normalised telemetry, and a restore order from the dependency graph."""

from __future__ import annotations

from readiness.vendors import ASSETS

RPO_H = {"data": 12, "identity": 12, "app": 24, "infra": 24, "edge": 24}


def assess(name: str, tier: str, a: dict) -> dict:
    issues: list[str] = []
    if a["backup_age_h"] > RPO_H[tier]:
        issues.append(f"last good backup {a['backup_age_h']}h old, target {RPO_H[tier]}h")
    if not a["immutable"]:
        issues.append("no immutable copy: ransomware can delete the only backup")
    if a["snapshot_age_h"] is None:
        issues.append("no hypervisor snapshot record")
    elif a["snapshot_age_h"] > 24:
        issues.append(f"snapshot {a['snapshot_age_h']}h old")
    if a["edr"] is False:
        issues.append("endpoint sensor offline: compromise would go unseen")
    elif a["edr"] is None:
        issues.append("not seen by endpoint security")
    score = max(0, 100 - 25 * len(issues))
    return {"name": name, "tier": tier, "score": score, "issues": issues,
            "status": "ready" if not issues else "at risk" if score >= 50 else "not recoverable"}


def restore_order(blocked: set[str]) -> list[dict]:
    deps = {n: d for n, _t, _s, d in ASSETS}
    done: list[str] = []
    while len(done) < len(deps):
        step = sorted(n for n in deps if n not in done and all(d in done for d in deps[n]))
        if not step:
            break
        done += step
    wave = {}
    for n in done:
        wave[n] = 1 + max((wave[d] for d in deps[n]), default=0)
    return [{"wave": wave[n], "name": n, "needs": deps[n], "blocked": n in blocked} for n in done]


def readiness(assets: dict[str, dict]) -> dict:
    rows = [assess(n, t, assets[n]) for n, t, _s, _d in ASSETS if n in assets]
    site = {n: s for n, _t, s, _d in ASSETS}
    for r in rows:
        r["site"] = site[r["name"]]
    blocked = {r["name"] for r in rows if r["status"] == "not recoverable"}
    return {"assets": rows, "restore_order": restore_order(blocked),
            "summary": {"ready": sum(r["status"] == "ready" for r in rows),
                        "at_risk": sum(r["status"] == "at risk" for r in rows),
                        "not_recoverable": len(blocked), "total": len(rows)}}
