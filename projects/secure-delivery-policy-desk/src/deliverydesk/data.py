"""Synthetic delivery estate for a fictional SaaS company. Nothing here is real."""
from __future__ import annotations

import random
from datetime import date

TODAY = date(2026, 12, 8)

CHECKS = {
    "secrets": "Secret scanning + push protection",
    "sast": "Static analysis",
    "deps": "Dependency scanning",
    "container": "Container image scanning",
    "iac": "Infrastructure-as-code scanning",
    "prompts": "Prompt and model-config lint",
}
CHECK_MINUTES = {"secrets": 0.4, "sast": 1.8, "deps": 1.2, "container": 3.0, "iac": 1.5, "prompts": 0.5}
RERUN_MINUTES = 9.0

MODES = {"secrets": "block", "sast": "report-only", "deps": "warn", "container": "report-only", "iac": "warn", "prompts": "report-only"}

REPOS = {
    "web-app": {"lang": "TypeScript", "path": "GitHub Actions: ci.yml, deploy.yml", "owner": "product-web"},
    "api": {"lang": "TypeScript", "path": "GitHub Actions: ci.yml, deploy.yml, migrate.yml", "owner": "product-core"},
    "worker": {"lang": "Python", "path": "GitHub Actions: ci.yml", "owner": "product-core"},
    "infra": {"lang": "Terraform", "path": "GitHub Actions: plan.yml, apply.yml", "owner": "infrastructure"},
    "assistant-service": {"lang": "Python", "path": "GitHub Actions: ci.yml, deploy.yml", "owner": "product-ai"},
}

# state: ok = installed and last run succeeded; failing = installed but the integration is broken; missing = not installed; n/a = does not apply
COVERAGE = {
    "web-app": {"secrets": ("ok", ""), "sast": ("ok", ""), "deps": ("ok", ""), "container": ("missing", "no image build step scanned"), "iac": ("n/a", ""), "prompts": ("n/a", "")},
    "api": {"secrets": ("ok", ""), "sast": ("failing", "scanner token expired 6 days ago, runs skipped"), "deps": ("ok", ""), "container": ("ok", ""), "iac": ("n/a", ""), "prompts": ("n/a", "")},
    "worker": {"secrets": ("ok", ""), "sast": ("ok", ""), "deps": ("ok", ""), "container": ("missing", "Dockerfile built in deploy.yml only on tags"), "iac": ("n/a", ""), "prompts": ("n/a", "")},
    "infra": {"secrets": ("ok", ""), "sast": ("n/a", ""), "deps": ("n/a", ""), "container": ("n/a", ""), "iac": ("failing", "plan.yml scans, apply.yml does not"), "prompts": ("n/a", "")},
    "assistant-service": {"secrets": ("ok", ""), "sast": ("missing", "not onboarded"), "deps": ("ok", ""), "container": ("ok", ""), "iac": ("n/a", ""), "prompts": ("missing", "12 prompt files and model.yaml are not linted")},
}

AI_ASSETS = [
    {"repo": "assistant-service", "path": "prompts/triage_system.md", "kind": "system prompt", "scanner_scope": "secrets only (no secrets found)"},
    {"repo": "assistant-service", "path": "prompts/summarise_candidate.md", "kind": "prompt template", "scanner_scope": "secrets only"},
    {"repo": "assistant-service", "path": "config/model.yaml", "kind": "model configuration", "scanner_scope": "secrets only"},
    {"repo": "assistant-service", "path": "evals/injection_suite.yaml", "kind": "behaviour tests", "scanner_scope": "not a scanner: behaviour tests are defined by Application Security"},
]

# today the severity/exposure here are what a scanner reports; "exploitable" and "compensating" are added by triage
FINDINGS = [
    dict(id="F-101", repo="api", check="deps", rule="ADV-2026-0412", title="fastcsv-lite 2.3.1 parses attacker-controlled quoting", severity="high", exploitable=True, exposure="internet", compensating=[], age_days=21, triage_h=30, fix_h=None, status="open"),
    dict(id="F-102", repo="api", check="sast", rule="sql-string-concat", title="Query built by string concatenation in reports.ts", severity="high", exploitable=False, exposure="internal", compensating=["admin-only route"], age_days=40, triage_h=70, fix_h=None, status="open"),
    dict(id="F-103", repo="web-app", check="sast", rule="dangerous-html", title="dangerouslySetInnerHTML in a markdown preview", severity="medium", exploitable=True, exposure="internet", compensating=["output sanitised by library"], age_days=12, triage_h=20, fix_h=None, status="mitigated"),
    dict(id="F-104", repo="worker", check="deps", rule="ADV-2026-0377", title="yamlish 1.8.0 unsafe load of crafted documents", severity="critical", exploitable=True, exposure="internal", compensating=[], age_days=9, triage_h=4, fix_h=None, status="open"),
    dict(id="F-105", repo="worker", check="sast", rule="subprocess-shell", title="shell=True with a variable in export job", severity="medium", exploitable=False, exposure="internal", compensating=[], age_days=33, triage_h=48, fix_h=96, status="fixed"),
    dict(id="F-106", repo="infra", check="iac", rule="s3-public-acl", title="Bucket exports-staging allows public read", severity="critical", exploitable=True, exposure="internet", compensating=["bucket empty"], age_days=3, triage_h=2, fix_h=None, status="mitigated"),
    dict(id="F-107", repo="infra", check="iac", rule="sg-open-ssh", title="Security group opens 22 to 0.0.0.0/0 for a bastion", severity="high", exploitable=False, exposure="internet", compensating=["bastion needs SSO session"], age_days=55, triage_h=26, fix_h=None, status="exception"),
    dict(id="F-108", repo="api", check="container", rule="base-image-eol", title="Base image has 14 known medium vulnerabilities", severity="medium", exploitable=False, exposure="internal", compensating=[], age_days=62, triage_h=90, fix_h=None, status="open"),
    dict(id="F-109", repo="assistant-service", check="deps", rule="ADV-2026-0501", title="imgscale 0.9.2 decompression bomb on user uploads", severity="medium", exploitable=True, exposure="internet", compensating=[], age_days=6, triage_h=8, fix_h=30, status="fixed"),
    dict(id="F-110", repo="assistant-service", check="container", rule="root-user", title="Container runs as root", severity="low", exploitable=False, exposure="internal", compensating=["read-only filesystem"], age_days=80, triage_h=120, fix_h=None, status="open"),
    dict(id="F-111", repo="web-app", check="deps", rule="ADV-2026-0288", title="tinyrouter 4.1.0 open redirect", severity="medium", exploitable=True, exposure="internet", compensating=[], age_days=15, triage_h=10, fix_h=40, status="fixed"),
    dict(id="F-112", repo="worker", check="secrets", rule="aws-access-key", title="Cloud access key in a test fixture (revoked)", severity="high", exploitable=False, exposure="internal", compensating=["key revoked"], age_days=18, triage_h=3, fix_h=5, status="fixed"),
]

# (check, rule, severity, exploitable, exposure, compensating, false_positive, weight)
HIT_RULES = [
    ("secrets", "aws-access-key", "critical", True, "internet", [], False, 2),
    ("secrets", "generic-high-entropy", "medium", False, "internal", [], True, 5),
    ("sast", "sql-string-concat", "high", True, "internet", [], False, 3),
    ("sast", "sql-string-concat", "high", False, "internal", ["admin-only route"], True, 5),
    ("sast", "dangerous-html", "medium", True, "internet", [], True, 4),
    ("sast", "hardcoded-test-token", "high", True, "internet", [], True, 6),
    ("sast", "subprocess-shell", "medium", True, "internet", [], False, 2),
    ("deps", "known-advisory", "high", True, "internet", [], False, 3),
    ("deps", "known-advisory", "medium", False, "internal", [], False, 6),
    ("iac", "sg-open-ssh", "high", False, "internet", ["SSO-gated bastion"], True, 3),
    ("iac", "s3-public-acl", "critical", True, "internet", [], False, 1),
    ("container", "base-image-eol", "medium", False, "internal", [], False, 6),
    ("container", "root-user", "low", False, "internal", ["read-only filesystem"], True, 4),
    ("prompts", "prompt-contains-internal-url", "low", False, "internal", [], True, 2),
]


def builds(n: int = 60) -> list[dict]:
    rng = random.Random(20261208)
    total = sum(r[7] for r in HIT_RULES)
    out = []
    for i in range(n):
        hits = []
        for _ in range(rng.choice([0, 0, 1, 1, 2, 3])):
            x = rng.random() * total
            for r in HIT_RULES:
                x -= r[7]
                if x <= 0:
                    hits.append({"check": r[0], "rule": r[1], "severity": r[2], "exploitable": r[3], "exposure": r[4], "compensating": r[5], "false_positive": r[6]})
                    break
        out.append({"id": f"B-{1000 + i}", "repo": list(REPOS)[i % len(REPOS)], "hits": hits})
    return out


BYPASSES = [
    {"id": "BY-1", "date": "2026-11-24", "repo": "api", "how": "admin merge", "check": "sast", "exception": None},
    {"id": "BY-2", "date": "2026-11-27", "repo": "web-app", "how": "[skip ci] in message", "check": "all", "exception": None},
    {"id": "BY-3", "date": "2026-12-02", "repo": "infra", "how": "admin merge", "check": "iac", "exception": "EX-3"},
]

OWNERS = {"maya@example.test": "product-core", "dev@example.test": "product-web", "ravi@example.test": "infrastructure", "sam@example.test": "product-ai", "lee@example.test": "product-core"}

SEED_EXCEPTIONS = [
    dict(id="EX-1", rule="subprocess-shell", repo="worker", finding="F-105", owner="maya@example.test", reason="Fixed argument list built from a constant table, checked in review", expiry="2026-12-20", requested="2026-11-10", status="approved"),
    dict(id="EX-2", rule="dangerous-html", repo="web-app", finding="F-103", owner="dev@example.test", reason="Markdown preview output goes through the sanitiser library before render", expiry="2027-02-01", requested="2026-11-12", status="approved"),
    dict(id="EX-3", rule="sg-open-ssh", repo="infra", finding="F-107", owner="ravi@example.test", reason="Bastion requires an SSO session and is the only way into the private subnets", expiry="2026-12-01", requested="2026-09-02", status="approved"),
    dict(id="EX-4", rule="hardcoded-test-token", repo="api", finding=None, owner="lee@example.test", reason="Token in tests/fixtures is a dummy value", expiry="2026-12-30", requested="2026-11-20", status="approved"),
    dict(id="EX-5", rule="hardcoded-test-token", repo="web-app", finding=None, owner="dev@example.test", reason="Dummy token for the mock server in e2e tests", expiry="2026-12-30", requested="2026-11-25", status="approved"),
    dict(id="EX-6", rule="hardcoded-test-token", repo="worker", finding=None, owner="maya@example.test", reason="Dummy token in unit-test fixtures for the queue client", expiry="2026-12-30", requested="2026-12-01", status="approved"),
]

ADVISORIES = {
    "ADV-2026-0412": {"package": "fastcsv-lite", "vulnerable_below": "2.3.5", "fixed": "2.3.5", "summary": "Quoted fields with an unterminated escape make the parser read past the row", "function": "parse_stream"},
    "ADV-2026-0377": {"package": "yamlish", "vulnerable_below": "2.0.0", "fixed": "2.0.0", "summary": "Default loader constructs objects from crafted tags", "function": "load"},
    "ADV-2026-0501": {"package": "imgscale", "vulnerable_below": "0.9.4", "fixed": "0.9.4", "summary": "Decompression bomb when resizing user uploads", "function": "resize"},
}

LOCKFILES = {
    "api": {"fastcsv-lite": "2.3.1", "tinyrouter": "4.2.0", "left-padder": "1.0.3"},
    "worker": {"yamlish": "1.8.0", "queue-client": "3.4.2"},
    "assistant-service": {"imgscale": "0.9.2", "httpkit": "5.1.0"},
}

CALL_SITES = {
    "api": [("src/imports/upload.ts", 14, "parse_stream(file)")],
    "worker": [("jobs/export.py", 33, "load(doc)")],
    "assistant-service": [],
}

REQUIRED_CHECKS = ["lint", "unit-tests", "secrets", "sast", "required-review"]
