"""Fictional environment: telemetry catalog, threat model, a baseline day and attack emulations. All names and addresses are invented."""

import random

FIELDS = ["actor", "action", "target", "resource", "country", "process", "outcome", "bytes"]
INDICATOR_FIELDS = {"actor", "ip"}
DAY = 86400

SOURCES = {
    # id: (title, domain, status, GB/day, USD per GB, lag minutes, onboarding days, fields)
    "idp": ("Identity provider", "identity", "ready", 12, 0.9, 3, 0, ["actor", "action", "target", "country", "outcome"]),
    "aws_audit": ("AWS CloudTrail", "cloud", "ready", 140, 0.35, 10, 0, ["actor", "action", "target", "resource", "outcome"]),
    "gcp_audit": ("GCP audit logs", "cloud", "ready", 60, 0.35, 8, 0, ["actor", "action", "target", "resource", "outcome", "bytes"]),
    "azure_activity": ("Azure activity", "cloud", "ready", 25, 0.35, 15, 0, ["actor", "action", "target", "resource", "outcome"]),
    "k8s_audit": ("Kubernetes audit", "infrastructure", "ready", 90, 0.5, 2, 0, ["actor", "action", "target", "resource", "outcome"]),
    "edr": ("Endpoint agent", "endpoint", "ready", 210, 0.4, 2, 0, ["actor", "action", "target", "resource", "process"]),
    "github_audit": ("Source and CI audit", "infrastructure", "raw", 4, 0.9, 20, 5, ["actor", "action", "target", "resource"]),
    "signing": ("Transaction signing service", "infrastructure", "missing", 2, 0.9, 1, 10, ["actor", "action", "target", "resource", "outcome", "bytes"]),
    "vpc_flow": ("Network flow logs", "infrastructure", "ready", 640, 0.25, 5, 0, ["actor", "target", "bytes"]),
    "saas": ("SaaS collaboration audit", "identity", "ready", 15, 0.6, 30, 0, ["actor", "action", "target", "resource"]),
}


def ev(source, ts, **kw):
    row = {"source": source, "ts": ts, "actor": "", "action": "", "target": "", "resource": "", "country": "", "process": "", "outcome": "ok", "bytes": 0}
    row.update(kw)
    return row


# Each technique: attack events (emulation), a second variant by a different actor and path (evasion), and benign look-alikes.
TECHNIQUES = [
    {"id": "T1562.008", "name": "Cloud audit logging disabled", "tactic": "Defense evasion", "source": "aws_audit", "weight": 5,
     "story": "An intruder with admin credentials stops or deletes the cloud audit trail before acting.",
     "values": "action: StopLogging, DeleteTrail, UpdateTrail, DescribeTrails, StartLogging",
     "attack": [dict(actor="svc-report", action="StopLogging", resource="trail/org-main")],
     "evasion": [dict(actor="j.okafor", action="DeleteTrail", resource="trail/eu-audit")],
     "benign": [(900, dict(actor="terraform-ci", action="UpdateTrail", resource="trail/org-main"))] +
               [(1200 * i, dict(actor="posture-scanner", action="DescribeTrails")) for i in range(1, 40)]},
    {"id": "T1098.001", "name": "Access key added to another account", "tactic": "Persistence", "source": "aws_audit", "weight": 4,
     "story": "An intruder creates a second access key on a different user to keep access.",
     "values": "action: CreateAccessKey; resource: other-user (key for someone else), self",
     "attack": [dict(actor="svc-report", action="CreateAccessKey", target="m.ortiz", resource="other-user")],
     "evasion": [dict(actor="j.okafor", action="CreateAccessKey", target="svc-billing", resource="other-user")],
     "benign": [(3000 * i, dict(actor=f"dev{i}", action="CreateAccessKey", target=f"dev{i}", resource="self")) for i in range(1, 9)]},
    {"id": "T1621", "name": "MFA push bombing", "tactic": "Credential access", "source": "idp", "weight": 4,
     "story": "Repeated push prompts until a tired user accepts one.",
     "values": "action: mfa.push; outcome: denied, ok",
     "attack": [dict(actor="a.silva", action="mfa.push", outcome="denied")] * 9,
     "evasion": [dict(actor="r.chen", action="mfa.push", outcome="denied")] * 6,
     "benign": [(700 * i, dict(actor=f"user{i % 30}", action="mfa.push", outcome="ok")) for i in range(1, 120)]},
    {"id": "T1078.004", "name": "Console sign-in from an unexpected country", "tactic": "Initial access", "source": "idp", "weight": 3,
     "story": "Stolen session or password used from a country where the company has no staff.",
     "values": "action: session.start; country: US, GB, IN (staffed), KP, RU (not staffed)",
     "attack": [dict(actor="m.ortiz", action="session.start", country="KP")],
     "evasion": [dict(actor="r.chen", action="session.start", country="RU")],
     "benign": [(800 * i, dict(actor=f"user{i % 30}", action="session.start", country=("US", "GB", "IN")[i % 3])) for i in range(1, 100)]},
    {"id": "T1537", "name": "Data copied to an outside cloud project", "tactic": "Exfiltration", "source": "gcp_audit", "weight": 5,
     "story": "Customer data is copied to a storage bucket in a project the company does not own.",
     "values": "action: storage.copy; resource: external, internal; bytes: size of the copy (large is over 1000000000)",
     "attack": [dict(actor="etl-sa", action="storage.copy", resource="external", bytes=42_000_000_000)],
     "evasion": [dict(actor="analyst-sa", action="storage.copy", resource="external", bytes=3_000_000_000)],
     "benign": [(4000, dict(actor="etl-sa", action="storage.copy", resource="internal", bytes=90_000_000_000)),
                (9000, dict(actor="docs-sa", action="storage.copy", resource="external", bytes=2_000_000))]},
    {"id": "T1552.007", "name": "Bulk read of cluster secrets", "tactic": "Credential access", "source": "k8s_audit", "weight": 4,
     "story": "A stolen service account lists secrets across namespaces.",
     "values": "action: list, get; target: secrets, pods; resource: all-namespaces, own-namespace",
     "attack": [dict(actor="sa:web", action="list", target="secrets", resource="all-namespaces")],
     "evasion": [dict(actor="sa:batch", action="list", target="secrets", resource="all-namespaces")],
     "benign": [(600 * i, dict(actor="sa:operator", action="get", target="secrets", resource="own-namespace")) for i in range(1, 120)] +
               [(500 * i, dict(actor="sa:monitor", action="list", target="pods", resource="all-namespaces")) for i in range(1, 140)]},
    {"id": "T1611", "name": "Privileged pod created", "tactic": "Privilege escalation", "source": "k8s_audit", "weight": 3,
     "story": "A privileged pod is used to reach the node underneath.",
     "values": "action: create; target: pods; resource: privileged, restricted",
     "attack": [dict(actor="sa:web", action="create", target="pods", resource="privileged")],
     "evasion": [dict(actor="dev7", action="create", target="pods", resource="privileged")],
     "benign": [(900 * i, dict(actor="sa:deployer", action="create", target="pods", resource="restricted")) for i in range(1, 90)]},
    {"id": "T1059.004", "name": "Interactive shell from a build runner", "tactic": "Execution", "source": "edr", "weight": 4,
     "story": "A poisoned build step opens a shell back to the attacker.",
     "values": "action: process.start; process: bash-reverse, bash; resource: ci-runner, laptop; target: external, internal",
     "attack": [dict(actor="runner-12", action="process.start", process="bash-reverse", resource="ci-runner", target="external")],
     "evasion": [dict(actor="runner-3", action="process.start", process="bash-reverse", resource="ci-runner", target="external")],
     "benign": [(400 * i, dict(actor=f"runner-{i % 20}", action="process.start", process="bash", resource="ci-runner", target="internal")) for i in range(1, 200)]},
    {"id": "T1555.003", "name": "Browser credential store read", "tactic": "Credential access", "source": "edr", "weight": 3,
     "story": "Malware on a laptop reads saved browser passwords and cookies.",
     "values": "action: file.read; target: browser-credentials, document; process: browser, unsigned, backup-agent",
     "attack": [dict(actor="lt-114", action="file.read", target="browser-credentials", process="unsigned", resource="laptop")],
     "evasion": [dict(actor="lt-027", action="file.read", target="browser-credentials", process="unsigned", resource="laptop")],
     "benign": [(900 * i, dict(actor=f"lt-{i:03}", action="file.read", target="browser-credentials", process="browser", resource="laptop")) for i in range(1, 80)]},
    {"id": "T1098.003", "name": "Privileged cloud role granted", "tactic": "Privilege escalation", "source": "azure_activity", "weight": 3,
     "story": "An account grants Owner to itself or a new identity outside the access pipeline.",
     "values": "action: roleAssignment.write; target: Owner, Reader; resource: manual, pipeline",
     "attack": [dict(actor="svc-report", action="roleAssignment.write", target="Owner", resource="manual")],
     "evasion": [dict(actor="intern-2", action="roleAssignment.write", target="Owner", resource="manual")],
     "benign": [(7000 * i, dict(actor="access-pipeline", action="roleAssignment.write", target="Owner", resource="pipeline")) for i in range(1, 6)] +
               [(5000 * i, dict(actor=f"dev{i}", action="roleAssignment.write", target="Reader", resource="manual")) for i in range(1, 12)]},
    {"id": "T1195.002", "name": "CI workflow changed to leak secrets", "tactic": "Initial access", "source": "github_audit", "weight": 4,
     "story": "A pushed workflow file sends repository secrets to an outside host.",
     "values": "action: workflow.push; target: outbound-secret-step, build-step; resource: unreviewed, reviewed",
     "attack": [dict(actor="dev9", action="workflow.push", target="outbound-secret-step", resource="unreviewed")],
     "evasion": [dict(actor="bot-deps", action="workflow.push", target="outbound-secret-step", resource="unreviewed")],
     "benign": [(2500 * i, dict(actor=f"dev{i}", action="workflow.push", target="build-step", resource="reviewed")) for i in range(1, 20)]},
    {"id": "T1657", "name": "Withdrawal signed outside policy", "tactic": "Impact (theft)", "source": "signing", "weight": 5,
     "story": "A signing request moves funds to an address that is not on the allow list.",
     "values": "action: sign.request; target: allowlisted, unlisted; outcome: ok, denied",
     "attack": [dict(actor="ops-key-2", action="sign.request", target="unlisted", resource="hot-wallet", bytes=1)],
     "evasion": [dict(actor="ops-key-5", action="sign.request", target="unlisted", resource="warm-wallet", bytes=1)],
     "benign": [(300 * i, dict(actor=f"ops-key-{i % 4}", action="sign.request", target="allowlisted", resource="hot-wallet")) for i in range(1, 280)]},
]
BY_ID = {t["id"]: t for t in TECHNIQUES}


def baseline_events():
    return [ev(t["source"], ts % DAY, **kw) for t in TECHNIQUES for ts, kw in t["benign"]]


def emulation_events(technique_id, variant="attack"):
    t = BY_ID[technique_id]
    start = random.Random(technique_id + variant).randrange(3600, DAY - 7200)
    return [ev(t["source"], start + 20 * i, **kw) for i, kw in enumerate(t[variant])]
