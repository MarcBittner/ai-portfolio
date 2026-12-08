"""Synthetic findings for a made-up release-control SaaS on AWS. Nothing here is real."""

TEAMS = {"flag-delivery": "Ana", "sdk": "Bo", "platform": "Cy", "data": "Dee"}

# exposure, impact: 1 (low) to 3 (high). truth is the hand label, never shown to either reader.
FINDINGS = [
    {"id": "F1", "source": "cloud", "team": "data", "exposure": 3, "impact": 3, "exploited": False, "age_days": 9, "truth": "real",
     "text": "S3 bucket holding customer event exports allows public read. Objects list without credentials from outside the account."},
    {"id": "F2", "source": "dependency", "team": "sdk", "exposure": 2, "impact": 2, "exploited": False, "age_days": 41, "truth": "noise",
     "text": "Vulnerable YAML parser flagged in the SDK repository. It is a test-only dependency and is not shipped in any released package."},
    {"id": "F3", "source": "code", "team": "flag-delivery", "exposure": 3, "impact": 3, "exploited": True, "age_days": 3, "truth": "real",
     "text": "Evaluation endpoint does not check that the environment key matches the project. A request with another tenant's project id returned their flag rules."},
    {"id": "F4", "source": "cloud", "team": "platform", "exposure": 1, "impact": 2, "exploited": False, "age_days": 22, "truth": "real",
     "text": "IAM role used by the build runner has iam:PassRole on every role in the account."},
    {"id": "F5", "source": "cloud", "team": "platform", "exposure": 1, "impact": 1, "exploited": False, "age_days": 60, "truth": "noise",
     "text": "Security group open to 0.0.0.0/0 on port 443. This is the public load balancer and is meant to accept HTTPS from anywhere."},
    {"id": "F6", "source": "code", "team": "data", "exposure": 2, "impact": 3, "exploited": False, "age_days": 35, "truth": "real",
     "text": "Export query is built by string concatenation with the user supplied segment name."},
    {"id": "F7", "source": "dependency", "team": "flag-delivery", "exposure": 2, "impact": 1, "exploited": False, "age_days": 12, "truth": "noise",
     "text": "Duplicate of an advisory already fixed: the flagged version no longer appears in the lockfile on the main branch."},
    {"id": "F8", "source": "code", "team": "sdk", "exposure": 2, "impact": 2, "exploited": False, "age_days": 5, "truth": "unsure",
     "text": "Scanner reports possible secret in a config sample. The value looks random."},
]

# For /api/check: kept apart from the findings above.
LABELLED = [
    ("Snapshot of the production database is shared publicly.", "real"),
    ("Admin API accepts requests without any token.", "real"),
    ("User input is concatenated into a shell command.", "real"),
    ("Role grants iam:* on every resource.", "real"),
    ("Flagged package is test-only and not shipped.", "noise"),
    ("Port 443 open on the public load balancer, which is meant to be reachable.", "noise"),
    ("Duplicate of an item already fixed on main.", "noise"),
    ("The finding refers to an example file that is never loaded.", "noise"),
    ("Scanner reports a possible issue; no detail given.", "unsure"),
    ("Value looks random.", "unsure"),
]

FLAG_CHANGES = [
    {"flag": "export-v2", "env": "production", "actor": "Dee", "change": "targeting: 10% -> 100%", "approved_by": "Ana"},
    {"flag": "auth-bypass-for-load-test", "env": "production", "actor": "Bo", "change": "off -> on", "approved_by": None},
    {"flag": "new-eval-path", "env": "staging", "actor": "Ana", "change": "off -> on", "approved_by": None},
]
