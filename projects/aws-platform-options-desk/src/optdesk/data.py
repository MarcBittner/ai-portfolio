"""Synthetic decisions and radar items. Scores are 1 (poor) to 5 (strong); every score carries its reason."""

from __future__ import annotations

DECISIONS: list[dict] = [
    {
        "id": "claims-api-compute",
        "title": "Where should the new claims-adjudication API run?",
        "context": "A regulated pharmacy-benefit workload with steady daytime traffic and month-end spikes. "
        "Three teams will build on it; one platform team must be able to support it.",
        "constraints": [
            {"id": "hipaa", "text": "Service must be eligible for protected health information"},
            {"id": "multi-az", "text": "Must run across at least two availability zones"},
        ],
        "criteria": [
            {"id": "ops", "name": "Operational load on the platform team", "weight": 25},
            {"id": "cost", "name": "Cost at steady load", "weight": 20},
            {"id": "scale", "name": "Handling of month-end spikes", "weight": 20},
            {"id": "portability", "name": "Reuse across the three teams", "weight": 15},
            {"id": "security", "name": "Fit with existing guardrails", "weight": 20},
        ],
        "options": [
            {
                "id": "eks", "name": "EKS with shared platform add-ons", "knockouts": [],
                "scores": {"ops": 2, "cost": 4, "scale": 4, "portability": 5, "security": 4},
                "notes": {"ops": "Upgrades, add-ons and node images stay with the platform team", "portability": "Same manifests for every team"},
            },
            {
                "id": "ecs", "name": "ECS on Fargate", "knockouts": [],
                "scores": {"ops": 4, "cost": 3, "scale": 4, "portability": 3, "security": 4},
                "notes": {"ops": "No nodes to patch", "cost": "Per-task pricing is higher at steady load"},
            },
            {
                "id": "lambda", "name": "Lambda behind API Gateway", "knockouts": [],
                "scores": {"ops": 5, "cost": 3, "scale": 5, "portability": 2, "security": 4},
                "notes": {"scale": "Scales to zero and bursts without capacity planning", "portability": "Locks the code to one runtime model"},
            },
            {
                "id": "ec2", "name": "Self-managed instances", "knockouts": ["multi-az"],
                "scores": {"ops": 1, "cost": 4, "scale": 2, "portability": 3, "security": 3},
                "notes": {"ops": "Patching and capacity are all ours"},
            },
        ],
    },
    {
        "id": "ai-enablement",
        "title": "How should teams get generative AI on AWS?",
        "context": "Several teams want model access for summarising member correspondence. Prompts can contain "
        "health information, so the data path and the audit trail matter more than raw model choice.",
        "constraints": [
            {"id": "hipaa", "text": "Service must be eligible for protected health information"},
            {"id": "no-train", "text": "Customer prompts must not be used to train shared models"},
        ],
        "criteria": [
            {"id": "data", "name": "Control of the data path", "weight": 30},
            {"id": "speed", "name": "Time to first team on it", "weight": 25},
            {"id": "choice", "name": "Model choice and upgrade path", "weight": 15},
            {"id": "cost", "name": "Predictable cost", "weight": 15},
            {"id": "ops", "name": "Operational load", "weight": 15},
        ],
        "options": [
            {
                "id": "managed", "name": "Managed model service with private endpoints", "knockouts": [],
                "scores": {"data": 4, "speed": 5, "choice": 4, "cost": 3, "ops": 5},
                "notes": {"speed": "Teams call one API; no hosting work", "cost": "Pay per token; needs budgets per team"},
            },
            {
                "id": "hosted", "name": "Models hosted on managed ML endpoints", "knockouts": [],
                "scores": {"data": 5, "speed": 3, "choice": 5, "cost": 3, "ops": 3},
                "notes": {"data": "Weights and traffic stay inside our accounts", "ops": "Capacity and scaling are ours"},
            },
            {
                "id": "eks-gpu", "name": "Self-run models on GPU nodes in EKS", "knockouts": [],
                "scores": {"data": 5, "speed": 1, "choice": 5, "cost": 2, "ops": 1},
                "notes": {"speed": "Months to stand up and secure", "cost": "GPU nodes idle between jobs"},
            },
            {
                "id": "public-api", "name": "Public model APIs outside the cloud account", "knockouts": ["hipaa", "no-train"],
                "scores": {"data": 1, "speed": 5, "choice": 4, "cost": 3, "ops": 5},
                "notes": {"data": "Prompts leave the account boundary"},
            },
        ],
    },
    {
        "id": "landing-zone",
        "title": "How should new AWS accounts be created and governed?",
        "context": "Account requests arrive weekly. Each account needs the same network, logging and identity "
        "baseline, and auditors ask for evidence that the baseline is still in place.",
        "constraints": [{"id": "audit", "text": "Baseline drift must be detectable and reportable"}],
        "criteria": [
            {"id": "guardrails", "name": "Strength of preventive guardrails", "weight": 30},
            {"id": "custom", "name": "Room for our own network design", "weight": 20},
            {"id": "speed", "name": "Time to a new account", "weight": 20},
            {"id": "evidence", "name": "Audit evidence", "weight": 20},
            {"id": "upkeep", "name": "Upkeep", "weight": 10},
        ],
        "options": [
            {
                "id": "ct", "name": "Managed landing zone only", "knockouts": [],
                "scores": {"guardrails": 4, "custom": 2, "speed": 4, "evidence": 4, "upkeep": 5},
                "notes": {"custom": "Network layout is largely fixed"},
            },
            {
                "id": "tf", "name": "Own Terraform account factory", "knockouts": [],
                "scores": {"guardrails": 3, "custom": 5, "speed": 3, "evidence": 3, "upkeep": 2},
                "notes": {"upkeep": "We own every upgrade of the baseline"},
            },
            {
                "id": "hybrid", "name": "Managed landing zone plus Terraform customisations", "knockouts": [],
                "scores": {"guardrails": 5, "custom": 4, "speed": 4, "evidence": 4, "upkeep": 3},
                "notes": {"guardrails": "Managed controls first, our modules add the rest"},
            },
            {
                "id": "manual", "name": "Console-built accounts with a checklist", "knockouts": ["audit"],
                "scores": {"guardrails": 1, "custom": 5, "speed": 2, "evidence": 1, "upkeep": 3},
                "notes": {"evidence": "Nothing proves the checklist was followed"},
            },
        ],
    },
]

RADAR: list[dict] = [
    {
        "id": "agent-runtime", "name": "Managed runtime for AI agents", "stage": "assess",
        "owner": "", "pilot_scope": "", "exit_criterion": "", "security_review": "none",
        "evidence": ["Vendor documentation read", "One internal prototype by a platform engineer"],
        "why": "Teams are asking where agents should run and how their tool calls are logged.",
    },
    {
        "id": "private-model-endpoints", "name": "Private endpoints for managed model access", "stage": "trial",
        "owner": "Platform security", "pilot_scope": "Member-correspondence summaries in one account",
        "exit_criterion": "Zero prompts leave the private network for 30 days; cost per summary under budget",
        "security_review": "in-progress",
        "evidence": ["Pilot ran 3 weeks", "Traffic captured: no public egress", "Cost per summary within budget"],
        "why": "Removes the public-API option for health-information prompts.",
    },
    {
        "id": "ipv6-vpc", "name": "IPv6-only subnets for internal services", "stage": "trial",
        "owner": "", "pilot_scope": "Two internal services", "exit_criterion": "",
        "security_review": "none",
        "evidence": ["Two services migrated"],
        "why": "Address space is running out in the shared network account.",
    },
    {
        "id": "policy-as-code", "name": "Policy-as-code checks in every pipeline", "stage": "adopt",
        "owner": "Cloud governance", "pilot_scope": "All pipelines", "exit_criterion": "Violations blocked before merge",
        "security_review": "passed",
        "evidence": ["Rolled out to 40 pipelines", "Drift findings fell week over week"],
        "why": "Turns written standards into checks teams cannot skip.",
    },
]

STAGES = ["assess", "trial", "adopt"]
