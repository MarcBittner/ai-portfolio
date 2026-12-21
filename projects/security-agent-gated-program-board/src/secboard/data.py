OWNERS = {
    "infra": "Infrastructure (cloud, Kubernetes, network, edge)",
    "it": "IT (endpoints, workforce identity)",
    "product": "Product Engineering (service code, within SLA)",
    "compliance": "Compliance (policy, audit evidence)",
    "security": "Security Engineering (tooling, detection, response)",
}

FINDINGS = [
    {"id": "F-101", "source": "sast", "title": "SQL built by string concat in lab-results export", "area": "code",
     "phi": True, "exploitable": True, "real": True, "fix": "Parameterize query; add unit test (MR #4412)"},
    {"id": "F-102", "source": "secrets", "title": "Cloud access key committed to a sample-kit service repo", "area": "code",
     "phi": False, "exploitable": True, "real": True, "fix": "Revoke key, rotate, add pre-commit scan (MR #4415)"},
    {"id": "F-103", "source": "cloud", "title": "Object bucket with test-kit scans readable by any account user", "area": "cloud",
     "phi": True, "exploitable": True, "real": True, "fix": "Apply bucket policy: deny non-service principals (Terraform MR #812)"},
    {"id": "F-104", "source": "sast", "title": "Hard-coded string flagged as password in a test fixture", "area": "code",
     "phi": False, "exploitable": False, "real": False, "fix": "Suppress with justification"},
    {"id": "F-105", "source": "dependency", "title": "Vulnerable image-resize library in partner portal", "area": "code",
     "phi": False, "exploitable": False, "real": True, "fix": "Bump to patched version (MR #4420)"},
    {"id": "F-106", "source": "cloud", "title": "Kubernetes pod running as root in results pipeline", "area": "cloud",
     "phi": True, "exploitable": True, "real": True, "fix": "Set runAsNonRoot and drop capabilities (Helm MR #377)"},
    {"id": "F-107", "source": "endpoint", "title": "Laptop without disk encryption in the fleet report", "area": "workforce",
     "phi": False, "exploitable": False, "real": True, "fix": "Enforce encryption via device policy"},
    {"id": "F-108", "source": "dependency", "title": "Advisory on a library only used in a build script", "area": "code",
     "phi": False, "exploitable": False, "real": False, "fix": "Suppress: not in the runtime image"},
    {"id": "F-109", "source": "agent-identity", "title": "Coding agent token has org-wide write scope", "area": "agents",
     "phi": False, "exploitable": True, "real": True, "fix": "Replace with repo-scoped read-only token; writes via MR only"},
    {"id": "F-110", "source": "questionnaire", "title": "Health plan asks for evidence of PHI access logging", "area": "client",
     "phi": True, "exploitable": False, "real": True, "fix": "Attach access-log retention config and sample query (with Compliance)"},
]

AGENTS = [
    {"id": "triage-agent", "role": "Classify, de-duplicate, rate and route findings", "scope": "read-only: scanner results, ticket queue", "write": False},
    {"id": "mr-review-agent", "role": "Security review of merge requests", "scope": "read-only: repos; comments on MRs", "write": False},
    {"id": "fix-agent", "role": "Draft remediation merge requests", "scope": "repo-scoped branch push; no merge rights", "write": True},
    {"id": "questionnaire-agent", "role": "Draft answers to client security questionnaires", "scope": "read-only: policies, evidence library", "write": False},
]

RISKS = [
    {"risk": "PHI exposure through cloud storage or pipeline misconfiguration", "level": "High", "owner": "infra", "treatment": "Guardrails in Terraform and Helm, checked continuously"},
    {"risk": "Over-privileged internal and coding agents", "level": "High", "owner": "security", "treatment": "Agent inventory, scoped tokens, read-only by default"},
    {"risk": "Slow answers to enterprise and health-plan reviews", "level": "Medium", "owner": "security", "treatment": "Questionnaire agent draft, human sign-off with Compliance"},
    {"risk": "Unpatched dependencies in partner-facing services", "level": "Medium", "owner": "product", "treatment": "Fix MRs within SLA by severity"},
]

BUDGET = [
    {"item": "Code and dependency scanning", "usd": 60000},
    {"item": "Cloud posture and runtime detection", "usd": 90000},
    {"item": "Model usage for security agents", "usd": 36000},
    {"item": "Pen test and external assurance", "usd": 70000},
]

MANUAL_TRIAGE_MIN = 25
