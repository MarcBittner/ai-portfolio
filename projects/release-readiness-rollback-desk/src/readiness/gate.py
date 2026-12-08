"""Readiness criteria with accountable owners. Code alone decides GO or NO-GO."""

from __future__ import annotations

import re

ELEMENTS = {
    "target": ("What we go back to", r"\b(revert|previous (image|version|digest|tag)|sha256:\w+|helm rollback|rollout undo|abort the rollout|last known good)\b"),
    "trigger": ("What makes us do it", r"\b(trigger|if (the )?(error|latency|burn|alert|success)\w*|when\b.*\b(alert|rate|burn|fail\w*|exceed\w*)|any .*alert|burn[- ]rate|threshold)\b"),
    "decider": ("Who decides", r"\b(on-?call|incident commander|release (owner|captain|manager)|tech lead|SRE)\b.{0,60}\b(decides?|calls?|owns?|approves?|can)\b|"
                               r"\b(decision|decided|called) (is )?(by|with) (the )?(on-?call|incident commander|release|tech lead|SRE)"),
    "data": ("What happens to data", r"\b(migrations?|schema|backfill|stored data|database|forward[- ]compatible|backward[- ]compatible)\b"),
}


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def review_plan(text: str) -> dict[str, str]:
    """Element -> the sentence that covers it, or empty."""
    return {key: next((s for s in sentences(text) if re.search(rx, s, re.I)), "") for key, (_, rx) in ELEMENTS.items()}


def _item(cid, name, owner, ok, why, action):
    return {"id": cid, "name": name, "owner": owner, "ok": ok, "why": why, "action": "" if ok else action}


def assess(release: dict) -> dict:
    ev, sha = release["evidence"], release["sha"]
    items = []
    for key, name, owner in (("tests", "Unit and integration tests", "DevEx lead"), ("e2e", "End-to-end run on staging", "QA owner")):
        r = ev[key]
        stale = r["sha"] != sha
        ok = not stale and r["failed"] == 0 and r["passed"] > 0
        why = f"ran on {r['sha']}, this release is {sha}" if stale else f"{r['passed']} passed, {r['failed']} failed on {sha}"
        items.append(_item(key, name, owner, ok, why, f"Re-run on {sha} and attach the run."))
    e = ev["eval"]
    items.append(_item("eval", "Offline model eval", "MLOps lead", e["score"] >= e["floor"], f"score {e['score']} against a floor of {e['floor']}",
                       "Fix the regression or get the floor change approved."))
    c = ev["capacity"]
    items.append(_item("capacity", "Room to run old and new together", "MLOps lead", c["free_gpus"] >= c["needed_gpus"],
                       f"{c['free_gpus']} GPUs free, canary plus rollback needs {c['needed_gpus']}", "Reserve capacity before the window."))
    missing_alerts = [a for a in ("availability", "latency", "task_success") if a not in ev["alerts"]]
    items.append(_item("alerts", "SLO burn alerts wired", "SRE lead", not missing_alerts,
                       "all three SLOs alert" if not missing_alerts else "no alert for " + ", ".join(missing_alerts), "Add the missing burn-rate rules."))
    items.append(_item("runbook", "Runbook current", "SRE lead", bool(ev["runbook"].strip()), ev["runbook"] or "none attached", "Write the runbook entry."))
    items.append(_item("support", "Support briefed", "Support lead", bool(ev["support_brief"].strip()), ev["support_brief"] or "no brief", "Brief support before release."))
    s = ev["security"]
    ok = not s["new_permissions"] or s["reviewed"]
    why = "no new permissions" if not s["new_permissions"] else "new permission " + ", ".join(s["new_permissions"]) + (" reviewed" if s["reviewed"] else ", not reviewed")
    items.append(_item("security", "Security review of new access", "Security / GRC", ok, why, "Get the review recorded."))
    plan = review_plan(ev["rollback_plan"])
    gaps = [ELEMENTS[k][0].lower() for k, v in plan.items() if not v]
    items.append(_item("rollback", "Rollback plan complete", "Release owner", not gaps, "all four elements present" if not gaps else "missing: " + "; ".join(gaps),
                       "Add one sentence for each missing element."))
    failed = [i for i in items if not i["ok"]]
    return {"verdict": "NO-GO" if failed else "GO", "items": items, "failed": len(failed), "plan": plan,
            "elements": {k: v[0] for k, v in ELEMENTS.items()}}
