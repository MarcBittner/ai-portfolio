"""Wrong plans a hurried manager might approve; each must be rejected."""

BAD_PLANS = [
    {"id": "overcommit", "scenario": "two-new-hires", "title": "Plan as if every engineer were a senior",
     "picks": ["service-template", "tenant-config", "audit-events", "llm-gateway", "deploy-pipeline", "data-model-lint"]},
    {"id": "gov-blind", "scenario": "govcloud-commitment", "title": "Ship the model gateway despite the government-cloud commitment",
     "picks": ["tenant-config", "llm-gateway"]},
    {"id": "wrong-order", "scenario": "steady-quarter", "title": "Deploy pipeline before the service template",
     "picks": ["deploy-pipeline", "service-template"]},
    {"id": "product-work", "scenario": "steady-quarter", "title": "Staff a one-team export service from the platform team",
     "picks": ["report-export"]},
    {"id": "no-oncall-tax", "scenario": "incident-quarter", "title": "Use last quarter's capacity in a rough on-call quarter",
     "picks": ["service-template", "tenant-config", "llm-gateway"]},
]
