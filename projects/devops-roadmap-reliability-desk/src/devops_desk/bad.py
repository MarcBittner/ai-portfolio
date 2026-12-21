"""Plans a hurried manager might approve; each must be rejected by engine.check()."""

from __future__ import annotations

BAD_PLANS = [
    {
        "id": "all-devops",
        "title": "Every engineer on DevOps platform work",
        "scenario": "steady-quarter",
        "picks": ["service-template", "pipeline-speed", "gitops-delivery", "deploy-automation", "terraform-platform"],
        "lesson": "The manager owns Database Engineering and Cloud Security Engineering too; the quarter has to fund all three.",
    },
    {
        "id": "overcapacity",
        "title": "A plan that ignores on-call and the operations reserve",
        "scenario": "steady-quarter",
        "picks": [
            "service-template", "pipeline-speed", "gitops-delivery", "terraform-platform", "secrets-rotation",
            "iam-least-priv", "audit-evidence", "restore-drills", "db-ha", "migration-gate",
        ],
        "lesson": "On-call and run work come off the top before roadmap work; the plan spends more than the strategic capacity.",
    },
    {
        "id": "dependency-skipped",
        "title": "GitOps before the service template",
        "scenario": "steady-quarter",
        "picks": ["gitops-delivery", "service-template", "restore-drills", "secrets-rotation"],
        "lesson": "Delivery automation depends on the golden-path template; the order matters.",
    },
    {
        "id": "audit-shortcut",
        "title": "An audit commitment without the evidence pipeline",
        "scenario": "regulated-audit",
        "picks": ["service-template", "secrets-rotation", "restore-drills"],
        "lesson": "When the audit lands, compliance evidence automation is committed; funding other security work does not substitute.",
    },
    {
        "id": "dr-blinded",
        "title": "An archive with no path into disaster recovery",
        "scenario": "dr-commitment",
        "picks": ["restore-drills", "recording-archive", "service-template", "secrets-rotation"],
        "lesson": "Under a DR commitment, anything with no path into the DR environment comes off the roadmap.",
    },
    {
        "id": "product-team-work",
        "title": "Staffing one product team's reporting database",
        "scenario": "steady-quarter",
        "picks": ["service-template", "reporting-store", "restore-drills", "secrets-rotation"],
        "lesson": "One team uses it and it is not a differentiator: hand it back with the template instead of staffing it centrally.",
    },
    {
        "id": "incident-shortcut",
        "title": "An incident quarter without the paging fixes",
        "scenario": "incident-quarter",
        "picks": ["service-template", "secrets-rotation", "restore-drills"],
        "lesson": "After a rough on-call quarter, the paging fixes and their on-call program come first.",
    },
]
