"""Facts for the desk: team, roadmap initiatives, environments, scenarios and operating state.

Everything here is made up but shaped like a therapy platform: session traffic, patient
records, a regulated audit, on-call rotations and a disaster-recovery target.
"""

from __future__ import annotations

ENVS = ["dev", "staging", "prod", "dr"]
ENV_LABEL = {
    "dev": "Development",
    "staging": "Staging",
    "prod": "Production",
    "dr": "Disaster recovery",
}
DISCIPLINES = ["devops", "database", "security"]
DISCIPLINE_LABEL = {
    "devops": "DevOps",
    "database": "Database Engineering",
    "security": "Cloud Security Engineering",
}
RAMP = 0.5
ONCALL_TAX = 0.15
OPS_BASE = 1.5  # engineer-quarters of run work held back before any roadmap work


def _i(
    iid: str,
    name: str,
    discipline: str,
    kind: str,
    effort: float,
    *,
    toil: float = 0,
    reliability: int = 0,
    security: int = 0,
    deps: tuple[str, ...] = (),
    strategy: bool = True,
    teams: int = 3,
    buy: float | None = None,
    differentiator: bool = False,
    prod_gate: str = "",
    dr_extra: float | None = None,
    dr_why: str = "",
) -> dict:
    return {
        "id": iid,
        "name": name,
        "discipline": discipline,
        "kind": kind,
        "effort": effort,
        "toil": toil,
        "reliability": reliability,
        "security": security,
        "deps": list(deps),
        "strategy": strategy,
        "teams": teams,
        "buy_cost": buy,
        "differentiator": differentiator,
        "prod_gate": prod_gate,
        "dr_extra": dr_extra,
        "dr_why": dr_why,
    }


INITIATIVES = [
    # Developer experience and delivery
    _i("service-template", "Golden-path service template: CI, observability and IaC module wired in", "devops", "developer experience", 1.0, toil=40, reliability=2, security=1),
    _i("pipeline-speed", "CI pipeline caching and sharded test runs (under 10 minutes on every pull request)", "devops", "developer experience", 0.75, toil=30, reliability=1, security=1, deps=("service-template",), strategy=False),
    _i("gitops-delivery", "GitOps delivery with Argo CD and Helm: one promotion path from staging to production", "devops", "delivery", 1.5, toil=50, reliability=3, security=1, deps=("service-template",),
       prod_gate="promotion needs an approved change record and a green staging smoke run", dr_extra=0.5, dr_why="the DR cluster runs its own Argo CD instance and sync window"),
    _i("terraform-platform", "Terraform platform modules for EKS, networking and IAM with a reviewed change path", "devops", "infrastructure as code", 2.25, toil=45, reliability=2, security=2, dr_extra=0.75, dr_why="the DR region needs its own module set and separate state"),
    _i("preview-envs", "Ephemeral preview environment for every pull request", "devops", "environment management", 1.5, toil=25, reliability=0, security=1, buy=0.6, strategy=False),
    _i("deploy-automation", "Progressive delivery: canary releases with automatic rollback on error-budget burn", "devops", "deployment automation", 1.5, toil=20, reliability=3, deps=("gitops-delivery",),
       prod_gate="canary on 10% of traffic for 30 minutes before full promotion"),
    # Reliability operations
    _i("oncall-alerting", "SLO monitoring and on-call program: Grafana dashboards, error-budget alerts, paging policy across three rotations", "devops", "reliability operations", 1.5, toil=25, reliability=3, deps=("service-template",)),
    _i("alert-tuning", "Post-incident follow-through and page-noise reduction: fix the top paging causes", "devops", "reliability operations", 0.75, toil=20, reliability=2, deps=("oncall-alerting",), strategy=False),
    # Database Engineering
    _i("migration-gate", "Schema migration safety gate: expand/contract checks and lock-time test in CI", "database", "database operations", 1.0, toil=15, reliability=2, deps=("service-template",),
       prod_gate="expand/contract only; destructive steps run after the release window"),
    _i("db-ha", "Postgres high availability: automated failover, connection pooling and read replicas", "database", "database reliability", 1.75, toil=10, reliability=3, security=2, dr_extra=1.0, dr_why="a cross-region replica and a tested promotion runbook"),
    _i("restore-drills", "Backup restore verification and quarterly restore drills with measured RPO and RTO", "database", "disaster recovery", 1.0, toil=10, reliability=3, security=1),
    _i("recording-archive", "Long-term session-recording archive with lifecycle and retention policy", "database", "data lifecycle", 1.25, toil=10, reliability=1, security=2,
       prod_gate="retention policy signed off by compliance", dr_why="the archive provider has no second-region replica option yet"),
    _i("reporting-store", "Reporting database for one product team's ad-hoc exports", "database", "one-team service", 1.0, teams=1),
    # Cloud Security Engineering
    _i("secrets-rotation", "Secrets management and automated credential rotation", "security", "secrets", 1.25, toil=20, reliability=2, security=3),
    _i("iam-least-priv", "IAM least privilege: role cleanup, short-lived credentials and quarterly access reviews", "security", "access controls", 1.5, toil=10, reliability=1, security=3),
    _i("audit-evidence", "Compliance evidence automation: control mapping, access logs and audit export", "security", "compliance", 1.75, toil=20, reliability=0, security=3, deps=("iam-least-priv",),
       prod_gate="read-only evidence collection; no change to production traffic"),
    _i("posture-drift", "Cloud posture scanning and drift detection with a remediation queue", "security", "cloud security", 1.25, toil=20, reliability=1, security=3, buy=0.6, strategy=False),
    _i("network-segmentation", "Network segmentation and egress controls for the patient-data subnets", "security", "network security", 1.5, toil=5, reliability=1, security=3, deps=("terraform-platform",),
       dr_extra=0.5, dr_why="the DR subnet mirror needs a second reviewed firewall policy"),
]
BY_ID = {i["id"]: i for i in INITIATIVES}


def _s(
    sid: str,
    title: str,
    blurb: str,
    *,
    senior: int,
    new: int,
    oncall_load: float = 1.0,
    requires: tuple[str, ...] = (),
    dr_commitment: bool = False,
    audit_commitment: bool = False,
    guided: bool = False,
) -> dict:
    return {
        "id": sid,
        "title": title,
        "blurb": blurb,
        "senior": senior,
        "new": new,
        "oncall_load": oncall_load,
        "requires": list(requires),
        "dr_commitment": dr_commitment,
        "audit_commitment": audit_commitment,
        "guided": guided,
    }


SCENARIOS = [
    _s("steady-quarter", "A steady quarter across the three disciplines",
       "Ten senior engineers and two new hires across DevOps, Database Engineering and Cloud Security. Plan the quarter, then look at the delivery path and the reliability desk.",
       senior=10, new=2, guided=True),
    _s("regulated-audit", "A compliance audit lands in the quarter",
       "The same team, plus a committed audit: the evidence pipeline is required this quarter and its dependencies come with it.",
       senior=10, new=2, requires=("audit-evidence",), audit_commitment=True),
    _s("dr-commitment", "A disaster-recovery readiness target lands",
       "The same team, plus a commitment to recover in-region and cross-region: restore drills are required and every item must have a path into the DR environment.",
       senior=10, new=2, requires=("restore-drills",), dr_commitment=True),
    _s("incident-quarter", "A rough on-call quarter",
       "Incident load doubles the on-call tax. The paging fixes and the on-call program have to come off the top before anything else.",
       senior=10, new=2, oncall_load=2.0, requires=("alert-tuning",)),
    _s("two-new-hires", "Four engineers still ramping",
       "Four of the eleven engineers joined this quarter and count for half. The same roadmap has to stay honest.",
       senior=7, new=4),
]
SBY_ID = {s["id"]: s for s in SCENARIOS}


# Operating state for the reliability desk (duty 3). All numbers are synthetic.
OPERATIONS = {
    "rotations": [
        {"id": "devops", "name": "DevOps primary", "discipline": "devops", "engineers": 6, "min_cover": 4, "tier": "primary"},
        {"id": "database", "name": "Database Engineering secondary", "discipline": "database", "engineers": 2, "min_cover": 3, "tier": "secondary"},
        {"id": "security", "name": "Cloud Security escalation", "discipline": "security", "engineers": 2, "min_cover": 3, "tier": "escalation"},
    ],
    "pages_per_week": 84,
    "page_target": 25,
    "paging_causes": [
        {"cause": "Disk and connection-pool alerts on the primary Postgres", "pages": 31},
        {"cause": "Certificate and credential expiry warnings", "pages": 18},
        {"cause": "Deploy-time 5xx spikes on the session API", "pages": 15},
        {"cause": "Flaky synthetic checks on staging", "pages": 12},
        {"cause": "Backup job retries", "pages": 8},
    ],
    "slo": {"name": "Session API availability", "target_pct": 99.9, "error_budget_used_pct": 72},
    "dr": {
        "restore_tested_days_ago": 148,
        "max_restore_age_days": 90,
        "rpo_target_minutes": 15,
        "rpo_achieved_minutes": 240,
        "rto_target_minutes": 60,
        "rto_achieved_minutes": 185,
        "failover_drilled": False,
    },
    "incidents": [
        {
            "id": "INC-2411",
            "title": "Primary Postgres failover left therapy-session writes read-only for 42 minutes",
            "started": "2026-11-24 02:14 UTC",
            "severity": "SEV-2",
            "minutes_to_detect": 6,
            "minutes_to_mitigate": 42,
            "commander": "DevOps on-call",
            "manager_escalation": True,
            "timeline": [
                {"time": "+0m", "step": "Alert: write errors on the session API", "who": "Monitoring"},
                {"time": "+6m", "step": "DevOps on-call acknowledges and pages Database secondary", "who": "On-call"},
                {"time": "+12m", "step": "Manager escalation joins; read-only failover confirmed", "who": "Engineering manager"},
                {"time": "+24m", "step": "Traffic failed over to replica; writes queued", "who": "Database on-call"},
                {"time": "+42m", "step": "Writes restored; incident mitigated", "who": "DevOps on-call"},
                {"time": "+1d", "step": "Post-incident review held; action items assigned", "who": "All three disciplines"},
            ],
            "actions": [
                {"id": "A-1", "action": "Automate the Postgres failover runbook and add a read-only guard alert", "owner": "Database on-call", "due": "2026-12-15", "state": "overdue", "closes_with": "db-ha"},
                {"id": "A-2", "action": "Add a write-path smoke check to the deploy pipeline", "owner": "", "due": "2026-12-20", "state": "open", "closes_with": "gitops-delivery"},
                {"id": "A-3", "action": "Run a full failover drill in the staging environment", "owner": "DevOps on-call", "due": "2026-12-10", "state": "done", "closes_with": "restore-drills"},
            ],
        },
        {
            "id": "INC-2420",
            "title": "Expired service credential stopped the audit-log shipper for 18 minutes",
            "started": "2026-12-06 17:41 UTC",
            "severity": "SEV-3",
            "minutes_to_detect": 11,
            "minutes_to_mitigate": 18,
            "commander": "Cloud Security on-call",
            "manager_escalation": False,
            "timeline": [
                {"time": "+0m", "step": "Alert: audit-log shipper stopped reporting", "who": "Monitoring"},
                {"time": "+11m", "step": "Cloud Security on-call acknowledges; credential expiry found", "who": "On-call"},
                {"time": "+18m", "step": "Credential rotated manually; shipper resumes", "who": "Cloud Security on-call"},
                {"time": "+2d", "step": "Post-incident review held; one action lacks an owner", "who": "Cloud Security"},
            ],
            "actions": [
                {"id": "A-4", "action": "Automate credential rotation and expiry alerts", "owner": "Cloud Security on-call", "due": "2026-12-18", "state": "open", "closes_with": "secrets-rotation"},
                {"id": "A-5", "action": "Add an audit-log freshness alert to the SLO dashboard", "owner": "", "due": "2026-12-22", "state": "open", "closes_with": "oncall-alerting"},
            ],
        },
    ],
}

# Delivery-path changes the manager can walk through the developer-experience pipeline.
CHANGES = [
    {"id": "schema-migration", "title": "Session-notes schema migration (expand/contract) plus a service release", "needs_migration": True, "needs_iac": False},
    {"id": "terraform-iam", "title": "Terraform change: tighten an IAM role used by the session API", "needs_migration": False, "needs_iac": True},
    {"id": "session-hotfix", "title": "Production hotfix for a session API 5xx spike", "needs_migration": False, "needs_iac": False},
    {"id": "credential-rotate", "title": "Rotate a service credential and roll the dependent service", "needs_migration": False, "needs_iac": True},
]
CHANGE_BY_ID = {c["id"]: c for c in CHANGES}


def capacity(s: dict) -> dict:
    gross = s["senior"] + s["new"] * RAMP
    oncall_cost = gross * ONCALL_TAX * s["oncall_load"]
    ops_reserve = OPS_BASE * (1 + (s["oncall_load"] - 1) * 0.5)
    strategic = gross - oncall_cost - ops_reserve
    return {
        "gross": round(gross, 2),
        "oncall_cost": round(oncall_cost, 2),
        "ops_reserve": round(ops_reserve, 2),
        "strategic": round(strategic, 2),
        "ops_share_pct": round(100 * (oncall_cost + ops_reserve) / gross, 1) if gross else 0.0,
    }
