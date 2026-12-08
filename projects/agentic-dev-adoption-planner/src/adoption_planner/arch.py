"""Architecture decision, onboarding plan, risks and product feedback. Rules decide; each item cites its fact."""
from __future__ import annotations

from typing import Any

from .extract import extract, first, tags_of

CENTRAL_TRIGGERS = ("airgap", "env_keys", "no_audit", "compliance")

AXES = [
    ("credentials", "provider keys live in the secret manager and are injected by the gateway; no key ever reaches a "
                    "workspace", "each workspace holds its own key"),
    ("egress", "workspaces reach one internal gateway and nothing else", "each workspace opens its own path out"),
    ("logging", "the gateway writes one audit record per session, outside the developer's control",
     "logs stay in the workspace the agent can modify"),
    ("policy", "approvals and allowlists are enforced in one place", "policy is a file each team may edit"),
]

REASON = {
    "airgap": "Workspaces have no internet, so the only way an agent reaches a model is through one internal gateway.",
    "env_keys": "Keys are already in environment variables; a central gateway removes them from workspaces.",
    "no_audit": "There is no audit trail; a central gateway is the one place that can write it for every session.",
    "compliance": "A regulator or auditor will ask who ran which agent; evidence must come from outside the workspace.",
}

TASKS = {
    "tls_inspect": (1, "customer-security", "Export the proxy's corporate CA and bake it into the workspace image"),
    "split_dns": (1, "customer-platform", "Publish the gateway name in the private zone resolvers workspaces use"),
    "idp": (2, "customer-platform", "Map identity-provider groups to workspace templates and approver roles"),
    "env_keys": (2, "customer-security", "Rotate every key found in workspace environments, then move to the vault"),
    "no_audit": (2, "fde", "Stand up the audit sink and wire gateway session records to it"),
    "human_gate": (3, "customer-security", "Agree approval tiers: which actions need a human and who may approve"),
    "dr": (5, "customer-platform", "Apply the same module in the second region and test failover of the gateway"),
    "finops": (4, "fde", "Tag workspaces and set budgets alerts per team"),
    "overlay_net": (2, "customer-platform", "Reach the gateway over the overlay network instead of public ingress"),
}

RISKS = {
    "tls_inspect": ("high", "Agent calls fail trust checks behind the inspecting proxy, which pushes developers to "
                            "bypass the gateway", "customer-security"),
    "env_keys": ("high", "Personal provider keys in workspaces: untracked spend, no revocation, leak exposure",
                 "customer-security"),
    "no_audit": ("high", "No evidence of what agents did, which blocks the audit", "customer-security"),
    "split_dns": ("medium", "Gateway name may not resolve from every network path developers use", "customer-platform"),
    "human_gate": ("medium", "Approval design can become the bottleneck once agent volume grows", "fde"),
    "airgap": ("medium", "Image, package and model access must be mirrored inside the boundary",
               "customer-platform"),
    "compliance": ("medium", "Controls must be shown to auditors as evidence, not described", "customer-security"),
    "direct_provider": ("high", "Developers are bypassing the gateway with direct provider calls", "customer-security"),
    "approval_wait": ("high", "Approval wait time is already cited as slower than manual work", "fde"),
}

FEEDBACK = {
    "tls_inspect": "Workspace templates should accept a trust bundle as a first-class input, not an image patch.",
    "human_gate": "Approval policy needs tiers (read, branch, merge, deploy) with separate approver pools.",
    "no_audit": "Session audit export should ship a ready-made schema for common SIEM formats.",
    "split_dns": "Template health check should test that the gateway name resolves from inside the workspace.",
}


def decide(facts: list[dict[str, Any]], c: dict[str, Any]) -> dict[str, Any]:
    tags = tags_of(facts)
    triggers = [t for t in CENTRAL_TRIGGERS if t in tags]
    central = bool(triggers)
    mode = "centralized harness" if central else "workspace-local pilot, then centralize"
    reasons = []
    for t in triggers:
        f = first(facts, t)
        assert f
        reasons.append({"tag": t, "why": REASON[t], "source": f["note"], "quote": f["quote"]})
    if not central:
        reasons.append({"tag": "scale", "why": "No regulatory or credential constraint forces it yet; start local to "
                        "learn, and centralize before a second team joins.", "source": "-", "quote": ""})
    cloud = "azure" if "azure" in tags else "aws"
    axes = [{"axis": a, "central": cen, "local": loc,
             "customer_today": _today(a, tags)} for a, cen, loc in AXES]
    summary = (f"Recommend a {mode} on {'Azure AKS' if cloud == 'azure' else 'AWS EKS'}. "
               + " ".join(r["why"] for r in reasons[:2]))
    return {"mode": mode, "cloud": cloud, "reasons": reasons, "axes": axes, "summary": summary}


def _today(axis: str, tags: set[str]) -> str:
    if axis == "credentials":
        return "personal keys in workspaces" if "env_keys" in tags else "no agent credentials in use yet"
    if axis == "egress":
        return "no direct internet" if "airgap" in tags else "open or proxy-inspected"
    if axis == "logging":
        return "none" if "no_audit" in tags else "not started"
    return "approval by a human on merge" if "human_gate" in tags else "none defined"


def waves(c: dict[str, Any]) -> list[dict[str, Any]]:
    order = {"platform": 0, "product": 1, "data": 2}
    teams = sorted(c["teams"], key=lambda t: (order[t["kind"]], t["devs"]))
    return [{"wave": i + 1, "team": t["name"], "devs": t["devs"], "start_week": 1 + 2 * i} for i, t in enumerate(teams)]


def plan(c: dict[str, Any]) -> dict[str, Any]:
    facts = extract(c["notes"])
    arch = decide(facts, c)
    tags = tags_of(facts)
    tasks = [{"week": 1, "owner": "fde", "title": "Kick off: confirm the environment facts below with the customer",
              "source": "-"}]
    for t, (wk, owner, title) in TASKS.items():
        f = first(facts, t)
        if f:
            tasks.append({"week": wk, "owner": owner, "title": title, "source": f["note"]})
    for w in waves(c):
        tasks.append({"week": w["start_week"] + 1, "owner": "fde",
                      "title": f"Wave {w['wave']}: onboard {w['team']} ({w['devs']} developers), review first sessions",
                      "source": "teams"})
    tasks.sort(key=lambda t: (t["week"], t["owner"]))
    risks = []
    for t, (sev, text, owner) in RISKS.items():
        f = first(facts, t)
        if f:
            risks.append({"severity": sev, "risk": text, "owner": owner, "source": f["note"], "quote": f["quote"]})
    risks.sort(key=lambda r: {"high": 0, "medium": 1}[r["severity"]])
    feedback = [{"feedback": FEEDBACK[t], "source": first(facts, t)["note"]}  # type: ignore[index]
                for t in FEEDBACK if t in tags]
    return {"customer": c["id"], "facts": facts, "architecture": arch, "waves": waves(c), "tasks": tasks,
            "risks": risks, "product_feedback": feedback}
