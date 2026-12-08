"""Synthetic tenant: identities, grants and access-log events for humans, service accounts and AI agents.
Everything is derived from the tables below; there is no stored 'last used' to trust."""
from __future__ import annotations

import copy

TENANT = "sample-tenant"
APPS = ("github", "aws-prod", "gcp-data", "crm", "mcp-gateway")
OUT_OF_SCOPE_APPS = ("payroll",)
RISKY_TOOLS = frozenset({"shell.exec", "fs.write", "http.fetch_any", "db.write"})
TOXIC_PAIRS = (("billing.create_payment", "billing.approve_payment"),)


def _id(kind, owner=None, manager=None, status="active", **kw):
    return {"kind": kind, "owner": owner, "manager": manager, "status": status, **kw}


IDENTITIES = {
    "h.tanaka": _id("human"),
    "k.adeyemi": _id("human", manager="h.tanaka"),
    "r.chen": _id("human", manager="h.tanaka", team="security"),
    "p.oduya": _id("human", manager="k.adeyemi"),
    "d.reyes": _id("human", manager="k.adeyemi"),
    "j.park": _id("human", manager="h.tanaka"),
    "m.santos": _id("human", manager="h.tanaka"),
    "l.moreau": _id("human", manager="h.tanaka"),
    "m.okafor": _id("human", manager="l.moreau"),
    "t.nguyen": _id("human", manager="k.adeyemi", status="terminated", terminated_days_ago=48),
    "a.lindqvist": _id("human", manager="k.adeyemi", status="terminated", terminated_days_ago=33),
    "sam.ortiz": _id("human", manager="l.moreau", status="leave", return_in_days=42),
    "svc-etl": _id("service", owner="l.moreau"),
    "svc-backup": _id("service", owner="d.reyes"),
    "svc-legacy-sync": _id("service", owner=None),
    "svc-deploy": _id("service", owner="k.adeyemi"),
    "svc-ci": _id("service", owner="p.oduya"),
    "break-glass-admin": _id("service", owner="r.chen"),
    "support-copilot": _id("agent", owner="j.park"),
    "code-review-agent": _id("agent", owner="k.adeyemi"),
    "research-agent": _id("agent", owner="l.moreau"),
    "invoice-triage-agent": _id("agent", owner="a.lindqvist"),
    "ops-runbook-agent": _id("agent", owner="d.reyes"),
}


def _g(gid, identity, app, role, level, perms, granted, source="sso", expires=None, tags=()):
    return {"id": gid, "identity": identity, "app": app, "role": role, "level": level, "perms": list(perms),
            "granted_days_ago": granted, "source": source, "expires_in_days": expires, "tags": list(tags)}


GRANTS = [
    _g("g01", "t.nguyen", "github", "org-owner", 3, ["repo.admin", "secrets.write", "members.write"], 610),
    _g("g02", "k.adeyemi", "github", "admin", 3, ["repo.admin", "secrets.write", "members.write"], 500),
    _g("g03", "p.oduya", "github", "maintainer", 2, ["repo.write", "pr.merge"], 300),
    _g("g04", "code-review-agent", "github", "app-token", 3,
       ["repo", "admin:org", "workflow", "write:packages", "delete_repo"], 40, "token", 90),
    _g("g05", "d.reyes", "aws-prod", "PowerUser", 2, ["ec2.manage", "s3.manage", "rds.manage"], 700),
    _g("g06", "d.reyes", "aws-prod", "ReadOnly", 1, ["ec2.describe", "s3.list"], 700),
    _g("g07", "svc-etl", "aws-prod", "AdministratorAccess", 3,
       ["iam.*", "ec2.*", "kms.*", "s3.GetObject", "s3.PutObject", "rds.*"], 420, "role"),
    _g("g08", "svc-backup", "aws-prod", "SnapshotOperator", 2,
       ["ec2.CreateSnapshot", "ec2.DescribeVolumes", "ec2.DeleteSnapshot", "ec2.CopySnapshot"], 380, "role"),
    _g("g09", "break-glass-admin", "aws-prod", "AdministratorAccess", 3, ["iam.assume-admin"], 400, "role",
       tags=("break-glass",)),
    _g("g10", "svc-legacy-sync", "aws-prod", "SyncWriter", 2, ["s3.GetObject", "s3.PutObject"], 900, "token", 90),
    _g("g11", "svc-deploy", "aws-prod", "Deployer", 2, ["ecs.UpdateService", "ecr.PushImage"], 200, "token", 60),
    _g("g12", "m.okafor", "gcp-data", "bigquery.admin", 3, ["bq.read", "bq.query", "bq.admin"], 520),
    _g("g13", "sam.ortiz", "gcp-data", "bigquery.admin", 3, ["bq.read", "bq.query", "bq.admin"], 480),
    _g("g14", "l.moreau", "gcp-data", "editor", 2, ["bq.read", "bq.query", "bq.write"], 350),
    _g("g15", "research-agent", "gcp-data", "viewer", 1, ["bq.read"], 50, "token", 60),
    _g("g16", "j.park", "crm", "admin", 3, ["crm.read", "crm.update", "crm.delete", "crm.export", "crm.admin"], 450),
    _g("g17", "support-copilot", "crm", "app-token", 2, ["crm.read", "crm.update"], 160, "token", None),
    _g("g18", "m.santos", "crm", "ap-clerk", 2, ["billing.create_payment"], 260),
    _g("g19", "m.santos", "crm", "ap-approver", 2, ["billing.approve_payment"], 120),
    _g("g20", "h.tanaka", "crm", "viewer", 1, ["crm.read"], 800),
    _g("g21", "invoice-triage-agent", "crm", "app-token", 2, ["crm.read", "invoices.write"], 100, "token", 45),
    _g("g22", "svc-ci", "github", "app-token", 2, ["repo.read", "actions.write"], 140, "token", 60),
    _g("g23", "research-agent", "mcp-gateway", "tool-grant", 2,
       ["web.search", "fs.read", "fs.write", "shell.exec", "http.fetch_any"], 70, "token", 60),
    _g("g24", "ops-runbook-agent", "mcp-gateway", "tool-grant", 1, ["web.search", "fs.read", "kb.read"], 90, "token", 60),
    _g("g25", "support-copilot", "mcp-gateway", "tool-grant", 1, ["kb.read", "crm.read"], 160, "token", 60),
    _g("g26", "r.chen", "github", "read", 1, ["repo.read"], 330),
    _g("g27", "r.chen", "aws-prod", "SecurityAudit", 1, ["iam.list", "cloudtrail.read"], 330),
    _g("g28", "p.oduya", "aws-prod", "ReadOnly", 1, ["ec2.describe", "s3.list"], 300),
]

PAYROLL_GRANTS = [_g("p01", "h.tanaka", "payroll", "admin", 3, ["payroll.read", "payroll.pay"], 900)]

EXCEPTIONS = {
    "break-glass-admin": {"type": "break-glass", "ticket": "SEC-114", "approved_by": "r.chen", "last_drill_days_ago": 62,
                          "note": "sealed credentials, quarterly drill"},
    "sam.ortiz": {"type": "leave", "ticket": "HR-2291", "approved_by": "h.tanaka", "note": "parental leave, returns in 42 days"},
}


def _reg(actions, last, every=7, span=88, src="app", by=None):
    """Events every `every` days from `last` days ago back through `span`, cycling through `actions`."""
    return [(d, actions[i % len(actions)], src, by) for i, d in enumerate(range(last, span, every))]


def _events() -> dict[str, list[tuple]]:
    return {
        "g01": [(2, "secrets.write", "198.51.100.77", "t.nguyen"), (30, "repo.admin", "198.51.100.77", "t.nguyen"),
                (57, "members.write", "10.0.4.12", "t.nguyen"), (60, "repo.admin", "10.0.4.12", "t.nguyen")],
        "g02": _reg(["repo.admin", "secrets.write", "members.write"], 1, 5, src="10.0.4.20", by="k.adeyemi"),
        "g03": _reg(["repo.write", "pr.merge"], 0, 3, src="10.0.4.31", by="p.oduya"),
        "g04": _reg(["repo"], 0, 2, src="runner-3", by="code-review-agent"),
        "g05": [(241, "ec2.manage", "10.0.4.40", "d.reyes"), (260, "s3.manage", "10.0.4.40", "d.reyes")],
        "g06": _reg(["ec2.describe", "s3.list"], 1, 6, src="10.0.4.40", by="d.reyes"),
        "g07": _reg(["s3.GetObject", "s3.PutObject"], 0, 1, src="etl-batch", by="svc-etl"),
        "g08": _reg(["ec2.CreateSnapshot", "ec2.DescribeVolumes", "ec2.DeleteSnapshot", "ec2.CopySnapshot"], 1, 1,
                    src="backup-cron", by="svc-backup"),
        "g09": [],
        "g10": _reg(["s3.PutObject", "s3.GetObject"], 9, 20, src="cron-legacy", by="svc-legacy-sync"),
        "g11": [(1, "ecs.UpdateService", "203.0.113.9", "p.oduya"), (3, "ecr.PushImage", "10.0.4.20", "k.adeyemi"),
                (5, "ecs.UpdateService", "203.0.113.9", "p.oduya"), (9, "ecr.PushImage", "10.0.4.20", "k.adeyemi"),
                (12, "ecs.UpdateService", "10.0.4.31", "p.oduya")],
        "g12": [(118, "bq.read", "10.0.4.52", "m.okafor"), (140, "bq.query", "10.0.4.52", "m.okafor")],
        "g13": [(130, "bq.read", "10.0.4.60", "sam.ortiz"), (150, "bq.query", "10.0.4.60", "sam.ortiz")],
        "g14": _reg(["bq.read", "bq.query", "bq.write"], 0, 4, src="10.0.4.70", by="l.moreau"),
        "g15": _reg(["bq.read"], 1, 3, src="agent-pool", by="research-agent"),
        "g16": _reg(["crm.read"], 0, 2, src="10.0.4.81", by="j.park"),
        "g17": _reg(["crm.read", "crm.update"], 0, 1, src="agent-pool", by="support-copilot"),
        "g18": _reg(["billing.create_payment"], 4, 9, src="10.0.4.90", by="m.santos"),
        "g19": _reg(["billing.approve_payment"], 6, 11, src="10.0.4.90", by="m.santos"),
        "g20": _reg(["crm.read"], 3, 14, src="10.0.4.5", by="h.tanaka"),
        "g21": _reg(["crm.read", "invoices.write"], 1, 2, src="agent-pool", by="invoice-triage-agent"),
        "g22": _reg(["repo.read", "actions.write"], 0, 1, src="runner-1", by="svc-ci"),
        "g23": _reg(["web.search", "fs.read"], 0, 2, src="agent-pool", by="research-agent"),
        "g24": _reg(["web.search", "fs.read", "kb.read"], 0, 2, src="agent-pool", by="ops-runbook-agent"),
        "g25": _reg(["kb.read", "crm.read"], 0, 1, src="agent-pool", by="support-copilot"),
        "g26": _reg(["repo.read"], 2, 9, src="10.0.4.11", by="r.chen"),
        "g27": _reg(["iam.list", "cloudtrail.read"], 2, 8, src="10.0.4.11", by="r.chen"),
        "g28": _reg(["ec2.describe", "s3.list"], 3, 8, src="10.0.4.31", by="p.oduya"),
        "p01": _reg(["payroll.read"], 5, 10, src="10.0.4.5", by="h.tanaka"),
    }


class Directory:
    """Mutable copy of the tenant. Writes happen only through gate.apply, after an approved proposal."""

    def __init__(self):
        self.identities = copy.deepcopy(IDENTITIES)
        self.grants = {g["id"]: copy.deepcopy(g) for g in GRANTS + PAYROLL_GRANTS}
        self.events = {k: [dict(day=d, action=a, src=s, by=b or "") for d, a, s, b in v] for k, v in _events().items()}
        self.exceptions = copy.deepcopy(EXCEPTIONS)
        self.revoked: dict[str, dict] = {}

    def grants_for(self, app: str) -> list[dict]:
        return [g for g in self.grants.values() if g["app"] == app and g["id"] not in self.revoked]
