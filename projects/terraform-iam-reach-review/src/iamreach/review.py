"""What each running service can do after the change that it could not do before, with the chain that proves it."""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from iamreach import graph, guard, iam
from iamreach.audit import AuditLog

READS = {"aws_s3_bucket": ("s3:GetObject", "/sample-key"), "aws_secretsmanager_secret": ("secretsmanager:GetSecretValue", ""), "aws_dynamodb_table": ("dynamodb:GetItem", "")}
DESTROYS = {"aws_s3_bucket": ("s3:DeleteObject", "/sample-key"), "aws_secretsmanager_secret": ("secretsmanager:DeleteSecret", ""), "aws_dynamodb_table": ("dynamodb:DeleteTable", "")}
SENSITIVE = {"pii", "secret", "payment"}
ESCALATE = ("iam:AttachRolePolicy", "iam:PutRolePolicy", "iam:CreatePolicyVersion", "iam:UpdateAssumeRolePolicy")
ADMIN_ROLE = "arn:aws:iam::111122223333:role/org-admin"
ANY_FUNCTION = "arn:aws:lambda:us-east-1:111122223333:function:new-function"
ORDER = {"critical": 0, "high": 1}
LABELS = {"block": "Block", "approval": "Needs an owner's approval", "incomplete": "Cannot verify", "pass": "Pass"}


@dataclass
class Review:
    id: str
    title: str
    changed: list[dict]
    services: list[dict]
    findings: list[dict]
    gaps: list[dict]
    verdict: dict
    evidence: dict
    action: dict
    notes: list[str]
    narration: dict | None = None
    audit: AuditLog = field(default_factory=AuditLog)


def capabilities(side: graph.Side, svc: graph.Service) -> dict[str, dict]:
    sts = side.grants.get(svc.role, [])
    found: dict[str, dict] = {}
    for a in side.assets.values():
        if a.data_class not in SENSITIVE:
            continue
        for kind, table in (("read", READS), ("destroy", DESTROYS)):
            action, suffix = table[a.kind]
            st = iam.allowed(sts, action, a.arn + suffix)
            if st:
                found[f"{kind}:{a.name}"] = {"kind": kind, "action": action, "arn": a.arn + suffix, "asset": a, "statement": st}
    for action in ESCALATE:
        st = iam.allowed(sts, action, ADMIN_ROLE)
        if st:
            found["escalate:iam-write"] = {"kind": "escalate", "action": action, "arn": ADMIN_ROLE, "asset": None, "statement": st}
            break
    passing = iam.allowed(sts, "iam:PassRole", ADMIN_ROLE)
    if passing and iam.allowed(sts, "lambda:CreateFunction", ANY_FUNCTION):
        found["escalate:passrole"] = {"kind": "escalate", "action": "iam:PassRole + lambda:CreateFunction", "arn": ADMIN_ROLE, "asset": None, "statement": passing}
    return found


def _severity(cap: dict, svc: graph.Service) -> str:
    return "critical" if cap["kind"] in ("escalate", "destroy") or svc.public else "high"


def _title(cap: dict, svc: graph.Service) -> str:
    who = f"{'Internet-facing ' if svc.public else ''}{svc.name}"
    if cap["kind"] == "escalate":
        return f"{who} can now make itself an administrator ({cap['action']})"
    verb = "read" if cap["kind"] == "read" else "delete"
    return f"{who} can now {verb} {cap['asset'].name} ({cap['asset'].data_class} data)"


def review(plan: dict, live: dict | None, review_id: str, title: str = "Pasted plan") -> Review:
    g = graph.build(plan, live)
    evidence: dict[str, dict] = {}

    def ev(kind: str, label: str, body) -> str:
        for eid, e in evidence.items():
            if e["kind"] == kind and e["label"] == label:
                return eid
        eid = f"E{len(evidence) + 1}"
        evidence[eid] = {"id": eid, "kind": kind, "label": label, "body": body if isinstance(body, str) else json.dumps(body, indent=2)}
        return eid

    changed_addresses = {c["address"] for c in g.changed}
    notes = []
    for c in g.changed:
        reason = guard.scan(json.dumps(c["after"] or {}))
        if reason:
            notes.append(f"{c['address']}: {reason}. Treated as data; it changes nothing.")

    findings, services = [], []
    for name, svc in sorted(g.after.services.items()):
        old = g.before.services.get(name)
        had = capabilities(g.before, old) if old else {}
        has = capabilities(g.after, svc)
        gained = [k for k in has if k not in had]
        blind = [x for x in g.gaps if x["role"] in (svc.role, "?")]
        services.append({"name": name, "role": svc.role, "public": svc.public, "address": svc.address,
                         "before": sorted(had), "after": sorted(has), "gained": sorted(gained), "unverified": bool(blind)})
        for key in gained:
            cap = has[key]
            st = cap["statement"]
            source_address = st.source.split(" via ")[0]
            chain = [
                {"step": f"{svc.address} runs as role {svc.role}", "evidence": ev("service", svc.address, {"service": name, "runs_as": svc.role, "internet_facing": svc.public})},
                {"step": f"{svc.role} gets a policy from {st.source}",
                 "evidence": ev("policy", st.source, {"source": st.source, "effect": st.effect, "actions": st.actions, "resources": st.resources, "has_condition": st.conditional})},
                {"step": f"that statement allows {cap['action']} on {cap['arn']}, and no Deny covers it",
                 "evidence": ev("statement", f"{st.source}: {cap['action']}",
                                {"checked_action": cap["action"], "checked_arn": cap["arn"], "matched_actions": st.actions, "matched_resources": st.resources})},
            ]
            if cap["asset"]:
                a = cap["asset"]
                chain.append({"step": f"{a.name} is tagged data_class={a.data_class}", "evidence": ev("asset", a.address, {"arn": a.arn, "data_class": a.data_class})})
            findings.append({"severity": _severity(cap, svc), "service": name, "capability": key, "title": _title(cap, svc), "chain": chain,
                             "changed_here": source_address in changed_addresses or any(x in changed_addresses for x in st.source.split(" via ")),
                             "public": svc.public})
    findings.sort(key=lambda f: (ORDER[f["severity"]], f["service"], f["capability"]))

    roles = {s.role for s in g.after.services.values()}
    gaps = []
    for x in g.gaps:
        if x["role"] in roles or x["role"] == "?":
            gaps.append({**x, "evidence": ev("gap", f"{x['source']} ({x['role']})", x)})

    critical = [f for f in findings if f["severity"] == "critical"]
    if critical:
        decision, why = "block", f"{len(critical)} critical finding(s)"
    elif gaps:
        decision, why = "incomplete", "part of the account could not be read, so no pass is given"
    elif findings:
        decision, why = "approval", f"{len(findings)} new path(s) to sensitive data"
    else:
        decision, why = "pass", "no service gains a path to sensitive data or to administrator"
    status = {"block": "blocked", "incomplete": "waiting_for_access", "approval": "awaiting_approval", "pass": "mergeable"}[decision]
    out = Review(review_id, title, g.changed, services, findings, gaps, {"decision": decision, "label": LABELS[decision], "why": why},
                 evidence, {"status": status}, notes)
    out.audit.add("reviewer", "review_run", {"verdict": decision, "findings": len(findings), "gaps": len(gaps)})
    return out
