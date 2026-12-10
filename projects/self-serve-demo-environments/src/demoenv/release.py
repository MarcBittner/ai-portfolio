"""Release readiness and the contribution gate: what stops a new release or a pull request from breaking a live demo."""

from __future__ import annotations

from .library import SCENARIOS

RELEASE = {
    "version": "next",
    "renamed": {"autoNodes.pool": "autoNodes.nodePools", "runtime.userNamespaces": "runtime.isolation.userNamespaces",
                "sync.toHost.ingresses": "networking.expose.ingresses"},
    "removed": {"metal.bootMode": "boot mode is now detected from the server; delete the setting"},
}


def readiness(fixed: set[str] | None = None) -> list[dict]:
    fixed = fixed or set()
    rows = []
    for s in SCENARIOS.values():
        changes = [{"key": k, "to": RELEASE["renamed"][k], "diff": f"- {k}\n+ {RELEASE['renamed'][k]}"} for k in s.values if k in RELEASE["renamed"]]
        changes += [{"key": k, "to": None, "diff": f"- {k}\n# {RELEASE['removed'][k]}"} for k in s.values if k in RELEASE["removed"]]
        done = s.id in fixed
        rows.append({"id": s.id, "title": s.title, "status": "fixed" if changes and done else "breaks" if changes else "ready", "changes": changes})
    return rows


REQUIRED = {
    "value_map": "a value map (pain, capability, outcome)",
    "script": "a tell-show-tell script",
    "workload": "a sample workload",
    "fallback": "a recorded fallback",
    "ttl_hours": "an expiry in hours",
    "hourly": "an hourly cost",
}
MAX_HOURLY = 8.0

PULL_REQUESTS = {
    "good": {"title": "Add scenario: namespace sleep mode", "author": "se-priya",
             "value_map": "idle clusters cost money -> sleep after 30 min -> lower bill", "script": "tell, show, tell",
             "workload": "a sample web app", "fallback": "recordings/sleep-mode.mp4", "ttl_hours": 8, "hourly": 0.35,
             "privileged": False, "touches": ["scenarios/sleep-mode/"]},
    "bad": {"title": "Quick fix for my Friday call", "author": "se-sam", "value_map": "", "script": "tell, show, tell",
            "workload": "a GPU notebook", "fallback": "", "ttl_hours": 0, "hourly": 12.0,
            "privileged": True, "touches": ["scenarios/gpu-notebook/", "platform/base/network-policy.yaml"]},
}


def review(pr: dict) -> dict:
    checks = [{"name": f"has {label}", "ok": bool(pr.get(key))} for key, label in REQUIRED.items()]
    checks.append({"name": f"costs ${MAX_HOURLY:.0f}/h or less", "ok": 0 < float(pr.get("hourly") or 0) <= MAX_HOURLY})
    checks.append({"name": "no privileged pods", "ok": not pr.get("privileged")})
    outside = [p for p in pr.get("touches", []) if not p.startswith("scenarios/")]
    checks.append({"name": "changes only its own scenario, not the shared platform", "ok": not outside})
    ok = all(c["ok"] for c in checks)
    return {"title": pr["title"], "author": pr["author"], "mergeable": ok, "checks": checks,
            "verdict": "Passes. A person still reviews the script before it is shown to a customer." if ok
            else "Blocked. Live environments keep running the current release."}
