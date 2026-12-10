"""Replay the day, join alerts into one incident, and replay it again with guardrails switched on."""

from .detections import DETECTIONS
from .world import ATTACK, EVENTS, LINKS

GUARDRAILS = {
    "managed-device": {
        "title": "Production roles only from a company-managed network",
        "kind": "Service control policy",
        "blocks": lambda e: e["action"] == "AssumeRoleWithSAML" and e["detail"].get("ip") != e["detail"].get("usual_ip"),
        "policy": {"Effect": "Deny", "Action": "sts:AssumeRoleWithSAML", "Resource": "*", "Condition": {"NotIpAddress": {"aws:SourceIp": "203.0.113.0/24"}}},
        "cost": "Staff on call from home need the company VPN.",
    },
    "no-new-keys": {
        "title": "Nobody creates long-lived access keys for another identity",
        "kind": "Service control policy",
        "blocks": lambda e: e["action"] == "CreateAccessKey" and e["detail"].get("for_user") != e["actor"],
        "policy": {"Effect": "Deny", "Action": "iam:CreateAccessKey", "NotResource": "arn:aws:iam::*:user/${aws:username}"},
        "cost": "Service credentials must move to short-lived roles.",
    },
    "protect-trail": {
        "title": "The organisation audit trail cannot be stopped",
        "kind": "Service control policy",
        "blocks": lambda e: e["action"] in ("StopLogging", "DeleteTrail"),
        "policy": {"Effect": "Deny", "Action": ["cloudtrail:StopLogging", "cloudtrail:DeleteTrail"], "Resource": "*"},
        "cost": "Almost none. Changes go through the security account.",
    },
    "snapshots-stay-home": {
        "title": "Only the backup role may change who can read a patient data snapshot",
        "kind": "Service control policy",
        "blocks": lambda e: e["action"] == "ModifyDBSnapshotAttribute" and bool(e["detail"].get("holds_patient_data")) and e["actor"] != "backup-job",
        "policy": {"Effect": "Deny", "Action": "rds:ModifyDBSnapshotAttribute", "Resource": "*", "Condition": {"StringEquals": {"aws:ResourceTag/data": "patient"},
                                                                                       "ArnNotLike": {"aws:PrincipalArn": "arn:aws:iam::*:role/backup-job"}}},
        "cost": "Snapshots must be tagged, and any other sharing goes through the backup role.",
    },
}

CONTAINMENT = [
    {"id": "isolate-laptop", "title": "Isolate laptop LT-SUP-14", "closes": "malware still running"},
    {"id": "revoke-sessions", "title": "Revoke sam.ortiz sign-on and role sessions", "closes": "stolen session"},
    {"id": "disable-key", "title": "Disable the new svc-reporting key", "closes": "backdoor key"},
    {"id": "unshare-snapshot", "title": "Remove outside access to the session-notes snapshot", "closes": "outside copy access"},
    {"id": "restart-trail", "title": "Restart the organisation audit trail", "closes": "blind spot"},
]


def alerts() -> list[dict]:
    return [
        {"detection": d.id, "title": d.title, "severity": d.severity, "technique": d.technique, "surface": d.surface, "event": e["id"], "time": e["time"], "actor": e["actor"]}
        for e in EVENTS
        for d in DETECTIONS
        if d.rule(e)
    ]


def incident() -> dict:
    found = alerts()
    roots = {LINKS.get(a["actor"], a["actor"]) for a in found}
    who = sorted(roots)[0] if len(roots) == 1 else ", ".join(sorted(roots))
    members = {who, *(k for k, v in LINKS.items() if v == who)}
    timeline = [{**e, "alerts": [a["title"] for a in found if a["event"] == e["id"]]} for e in EVENTS if e["actor"] in members]
    patient = any(e["detail"].get("holds_patient_data") for e in timeline)
    return {
        "id": "INC-1",
        "severity": "SEV1" if patient else "SEV2",
        "person": who,
        "identities": sorted(members),
        "surfaces": sorted({e["source"] for e in timeline}),
        "patient_data": patient,
        "alerts": len(found),
        "timeline": timeline,
    }


def replay(enabled: set[str]) -> dict:
    """An attack step that is blocked ends the chain: every later attack step depended on it."""
    stopped_at, blocked_by, steps = None, None, []
    for e in EVENTS:
        if e["id"] not in ATTACK:
            continue
        hit = next((g for g in GUARDRAILS if g in enabled and GUARDRAILS[g]["blocks"](e)), None)
        if stopped_at:
            outcome = "never happens"
        elif hit:
            outcome, stopped_at, blocked_by = "blocked", e["id"], hit
        else:
            outcome = "succeeds"
        steps.append({"event": e["id"], "time": e["time"], "action": e["action"], "outcome": outcome})
    reached = {s["event"] for s in steps if s["outcome"] == "succeeds"}
    benign_blocked = [e["id"] for e in EVENTS if e["id"] not in ATTACK and any(GUARDRAILS[g]["blocks"](e) for g in enabled if g in GUARDRAILS)]
    return {"steps": steps, "stopped_at": stopped_at, "blocked_by": blocked_by, "patient_data_leaves": "E10" in reached, "normal_work_blocked": benign_blocked}
