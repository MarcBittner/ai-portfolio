"""Blameless postmortem draft assembled from the investigation, never from free text."""
from __future__ import annotations

from . import slo
from .generate import SERVICES, hhmm

PREVENT = {
    "bad_deploy": [("prevent", "Gate promotion on a canary that compares GPU memory and restart rate with the previous revision"),
                   ("detect", "Alert on GPU memory above 90 percent within 10 minutes of a sync"),
                   ("mitigate", "Automate rollback when the canary error rate exceeds the SLO burn threshold")],
    "gpu_saturation": [("prevent", "Raise the autoscaler ceiling and add a GPU pool headroom target of 20 percent"),
                       ("detect", "Alert on pending pods for more than 5 minutes while the autoscaler is at its maximum"),
                       ("mitigate", "Pre-approve load shedding for batch traffic as a one-click runbook step")],
    "dependency_failure": [("prevent", "Keep a warm secondary RPC provider with weighted routing"),
                           ("detect", "Alert on peer count and block lag per provider, not only on proxy errors"),
                           ("mitigate", "Automate provider failover behind an approval step")],
    "noisy_alert": [("detect", "Move the rule to the 5-minute and 30-minute multi-window form"),
                    ("prevent", "Review every page that closed with no action in the weekly reliability meeting")],
    "config_drift": [("prevent", "Deny direct edits to autoscaler objects in production; changes go through Git"),
                     ("detect", "Page on OutOfSync for tier 0 applications after 5 minutes"),
                     ("mitigate", "Let ArgoCD self-heal revert unauthorised edits")],
    "false_alarm": [("detect", "Silence node alerts automatically for the duration of an approved change window"),
                    ("prevent", "Link change tickets to alert silences so the window ends cleanly")],
}


def draft(inc: dict, res: dict, approved: list[str]) -> dict:
    c = res["conclusion"]
    tags = inc["tags"]
    err_tags = [t for t, s in tags.items() if s["kind"] == "error"]
    impact = None
    for t in err_tags:
        s = tags[t]["series"]
        tier = SERVICES[tags[t]["svc"]]["tier"]
        pct = slo.budget_spent_pct(s, slo.TIERS[tier]["slo"])
        if impact is None or pct > impact["budget_spent_pct"]:
            impact = {"service": tags[t]["svc"], "tier": tier, "slo": slo.TIERS[tier]["slo"], "budget_spent_pct": pct,
                      "budget_minutes_30d": slo.budget_minutes(slo.TIERS[tier]["slo"]),
                      "peak_error_pct": max(s)}
    assert impact is not None
    impact["needs_postmortem"] = impact["budget_spent_pct"] > 10
    timeline = [{"time": e["time"], "text": f"{e['svc']}: {e['text']}"} for e in inc["events"]]
    timeline.append({"time": inc["alarm"]["time"], "text": f"Alert: {inc['alarm']['text']}"})
    timeline.append({"time": hhmm(inc["now"]), "text": "Investigation complete; recommendation drafted"})
    timeline.sort(key=lambda x: x["time"])
    return {
        "title": f"{inc['title']}: {c['label']}",
        "status": "draft: blameless, generated from the investigation evidence",
        "summary": c["text"],
        "impact": impact,
        "timeline": timeline,
        "root_cause": c["label"],
        "what_went_well": ["Every conclusion cites metrics, events or runbook text that can be opened"],
        "what_went_wrong": ["No automated check caught the change before users did"] if c["cause"] in
        ("bad_deploy", "config_drift", "gpu_saturation") else [],
        "actions_taken": approved or ["None approved in this session"],
        "action_items": [{"class": k, "item": v, "owner": "owning team", "due": "next sprint"} for k, v in PREVENT.get(c["cause"], [])],
        "evidence": c["evidence"],
    }
