"""Synthetic target and raw scanner output. Every name, advisory id and secret is made up; nothing real is scanned."""
from __future__ import annotations

REPO = "ledger-svc"
TREE = [
    "src/payments/webhooks.py", "src/payments/reports.py", "src/auth/tokens.py", "tests/test_webhooks.py",
    "web/src/Receipt.tsx", "web/package.json", "requirements.txt", "Dockerfile",
    "deploy/helm/templates/deployment.yaml", "deploy/ci.yaml", ".env.example",
    "terraform/iam.tf", "terraform/eks.tf",
]
STACK = "Python FastAPI, TypeScript React, Postgres, K8s on EKS (Helm, Terraform), Kyverno"
ENTRYPOINTS = {
    "src/payments/webhooks.py": "POST /webhooks/partner (unauthenticated, partner-supplied callback URL)",
    "src/payments/reports.py": "GET /reports?account= (authenticated, user-supplied filter)",
    "src/auth/tokens.py": "every authenticated route (JWT verification)",
    "web/src/Receipt.tsx": "receipt page, input passed through DOMPurify before render",
}

RAW = {
    "semgrep": {"results": [
        {"check_id": "python.fastapi.ssrf.requests-user-url", "path": "src/payments/webhooks.py",
         "start": {"line": 42}, "extra": {"severity": "ERROR", "message": "requests.get called with a user-controlled URL"}},
        {"check_id": "python.requests.audit.ssrf-taint", "path": "src/payments/webhooks.py",
         "start": {"line": 42}, "extra": {"severity": "WARNING", "message": "tainted value reaches an outbound HTTP request"}},
        {"check_id": "python.sqlalchemy.sqli.text-fstring", "path": "src/payments/reports.py",
         "start": {"line": 88}, "extra": {"severity": "ERROR", "message": "f-string interpolated into sqlalchemy text()"}},
        {"check_id": "python.jwt.none-algorithm-accepted", "path": "src/auth/tokens.py",
         "start": {"line": 17}, "extra": {"severity": "ERROR", "message": "jwt.decode accepts algorithms from the token header"}},
        {"check_id": "javascript.react.dangerouslysetinnerhtml", "path": "web/src/Receipt.tsx",
         "start": {"line": 23}, "extra": {"severity": "WARNING", "message": "dangerouslySetInnerHTML with a non-literal"}},
        {"check_id": "python.lang.assert-used", "path": "tests/test_webhooks.py",
         "start": {"line": 9}, "extra": {"severity": "INFO", "message": "assert used"}},
    ]},
    "trivy": {"Results": [
        {"Target": "requirements.txt", "Vulnerabilities": [
            {"VulnerabilityID": "ADV-2026-0101", "PkgName": "pyjwt", "InstalledVersion": "2.3.0", "FixedVersion": "2.8.0", "Severity": "HIGH"},
            {"VulnerabilityID": "ADV-2026-0102", "PkgName": "starlette", "InstalledVersion": "0.27.0", "FixedVersion": "0.36.2", "Severity": "MEDIUM"},
            {"VulnerabilityID": "ADV-2026-0103", "PkgName": "pytest-snapshot", "InstalledVersion": "0.8.0", "FixedVersion": "0.9.0", "Severity": "HIGH", "Dev": True},
        ]},
        {"Target": "web/package.json", "Vulnerabilities": [
            {"VulnerabilityID": "ADV-2026-0104", "PkgName": "lodash", "InstalledVersion": "4.17.10", "FixedVersion": "4.17.21", "Severity": "HIGH"},
        ]},
        {"Target": "Dockerfile (base image)", "Vulnerabilities": [
            {"VulnerabilityID": "ADV-2026-0105", "PkgName": "libexpat", "InstalledVersion": "2.5.0", "FixedVersion": "", "Severity": "MEDIUM", "NoFix": True},
        ]},
    ]},
    "gitleaks": [
        {"RuleID": "aws-access-key", "File": ".env.example", "StartLine": 3, "Match": "AKIAEXAMPLE000000000"},
        {"RuleID": "generic-api-key", "File": "deploy/ci.yaml", "StartLine": 31, "Match": "sk_live_sample_9f3a...redacted"},
    ],
    "checkov": {"failed_checks": [
        {"check_id": "CKV_K8S_20", "resource": "Deployment.ledger-svc", "file_path": "deploy/helm/templates/deployment.yaml",
         "file_line_range": [37, 52], "check_name": "Containers should not run with allowPrivilegeEscalation"},
        {"check_id": "CKV_K8S_14", "resource": "Deployment.ledger-svc", "file_path": "deploy/helm/templates/deployment.yaml",
         "file_line_range": [30, 52], "check_name": "Image tag should be fixed, not latest"},
        {"check_id": "CKV_K8S_21", "resource": "Namespace.payments", "file_path": "deploy/helm/templates/deployment.yaml",
         "file_line_range": [1, 6], "check_name": "No NetworkPolicy selects the pods"},
        {"check_id": "CKV_AWS_IAM_1", "resource": "aws_iam_policy.ledger_irsa", "file_path": "terraform/iam.tf",
         "file_line_range": [12, 24], "check_name": "IAM policy allows s3:* on *"},
        {"check_id": "CKV_AWS_79", "resource": "aws_launch_template.nodes", "file_path": "terraform/eks.tf",
         "file_line_range": [44, 58], "check_name": "Instance metadata service v2 not required (hop limit 2)"},
    ]},
}

# Ground truth keyed by (file, line, category). verdict: tp | fp | noise. Used only by the evaluation.
TRUTH = {
    ("src/payments/webhooks.py", 42, "ssrf"): ("tp", ""),
    ("src/payments/reports.py", 88, "sqli"): ("tp", ""),
    ("src/auth/tokens.py", 17, "jwt-alg"): ("tp", ""),
    ("web/src/Receipt.tsx", 23, "xss"): ("fp", "input is sanitized with DOMPurify before the sink"),
    ("tests/test_webhooks.py", 9, "assert"): ("noise", "test-only file"),
    ("requirements.txt", 0, "ADV-2026-0101"): ("tp", ""),
    ("requirements.txt", 0, "ADV-2026-0102"): ("tp", ""),
    ("requirements.txt", 0, "ADV-2026-0103"): ("noise", "dev-only dependency, not shipped"),
    ("web/package.json", 0, "ADV-2026-0104"): ("tp", ""),
    ("Dockerfile (base image)", 0, "ADV-2026-0105"): ("noise", "no fixed version exists; track, do not page"),
    (".env.example", 3, "secret"): ("fp", "documented placeholder value"),
    ("deploy/ci.yaml", 31, "secret"): ("tp", ""),
    ("deploy/helm/templates/deployment.yaml", 37, "priv-esc"): ("tp", ""),
    ("deploy/helm/templates/deployment.yaml", 30, "latest-tag"): ("tp", ""),
    ("deploy/helm/templates/deployment.yaml", 1, "no-netpol"): ("tp", ""),
    ("terraform/iam.tf", 12, "iam-wildcard"): ("tp", ""),
    ("terraform/eks.tf", 44, "imds-v2"): ("tp", ""),
}
