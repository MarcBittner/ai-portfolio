from __future__ import annotations

CONTROLS = {
    "secrets": ["HIPAA 164.312(a)(1) access control", "SOC 2 CC6.1", "ISO 27001 A.8.24"],
    "deps": ["HIPAA 164.308(a)(1)(ii)(A) risk analysis", "SOC 2 CC7.1", "ISO 27001 A.8.8"],
    "iac": ["HIPAA 164.312(a)(2)(iv) encryption", "SOC 2 CC6.6", "ISO 27001 A.8.24"],
    "image": ["HIPAA 164.312(c)(1) integrity", "SOC 2 CC8.1", "ISO 27001 A.8.32"],
    "sbom": ["SOC 2 CC7.1", "ISO 27001 A.5.9"],
    "review": ["SOC 2 CC8.1", "ISO 27001 A.8.32"],
}

SCENARIOS = {
    "clean": {"label": "Clean change: every check passes", "fail": []},
    "dep-cve": {"label": "A dependency has a critical vulnerability", "fail": ["deps"]},
    "secret": {"label": "A cloud access key is committed in the diff", "fail": ["secrets"]},
    "public-db": {"label": "Terraform makes the patient database public and unencrypted", "fail": ["iac"]},
    "unsigned": {"label": "Image built outside the pipeline, no signature", "fail": ["image"]},
    "ai-code": {"label": "AI-written change with a hard-coded token and no human review", "fail": ["secrets", "review"]},
}

STAGES = [
    ("secrets", "Secret scan on the diff", "gitleaks"),
    ("deps", "Dependency risk (known vulnerabilities, licences)", "osv-scanner"),
    ("iac", "Terraform policy scan (encryption, public access, logging)", "checkov / OPA"),
    ("sbom", "Software bill of materials generated and attached", "syft"),
    ("image", "Container image signed and signature verified", "cosign"),
    ("review", "Branch protection: approved by a human, checks green", "GitHub rulesets"),
]

DETAIL = {
    ("secrets", False): "no secrets in 14 changed files",
    ("secrets", True): "AWS access key pattern in services/orders/config.py line 12",
    ("deps", False): "212 packages, 0 critical, 0 high",
    ("deps", True): "critical CVE in a transitive package (fix: bump to the patched release)",
    ("iac", False): "41 resources, 0 violations",
    ("iac", True): "aws_db_instance.patients: publicly_accessible=true, storage_encrypted=false",
    ("sbom", False): "SPDX document attached to the build",
    ("sbom", True): "",
    ("image", False): "signature verified against the release key",
    ("image", True): "no signature found for the image digest",
    ("review", False): "1 approval from a code owner, status checks green",
    ("review", True): "no approving review from a human code owner",
}

FIXES = {
    "secrets": "Rotate the key now, remove it from history, load it from the secrets manager.",
    "deps": "Bump the package to the patched version and rerun; an exception needs a dated waiver.",
    "iac": "Set publicly_accessible=false and storage_encrypted=true with a KMS key, then rerun.",
    "image": "Rebuild in the pipeline so it is signed; the cluster admission policy refuses unsigned images anyway.",
    "review": "A human code owner must approve; AI-written code passes the same gates as any other.",
}


class ComplianceError(ValueError):
    pass


def run(scenario: str) -> dict:
    if scenario not in SCENARIOS:
        raise ComplianceError("unknown scenario")
    failing = set(SCENARIOS[scenario]["fail"])
    stages = []
    for key, name, tool in STAGES:
        bad = key in failing
        stages.append({"id": key, "name": name, "tool": tool, "ok": not bad, "detail": DETAIL[(key, bad)], "controls": CONTROLS[key], "fix": FIXES.get(key) if bad else None})
    blocked = bool(failing)
    return {
        "scenario": scenario, "label": SCENARIOS[scenario]["label"], "stages": stages, "blocked": blocked,
        "decision": "Blocked before any environment is touched." if blocked else "All checks passed. The change may go to the staged rollout.",
        "evidence": {"controls_checked": sorted({c for s in stages for c in s["controls"]}), "records_kept": "check results, SBOM and signature are stored with the build for the audit"},
        "workflow": WORKFLOW,
    }


WORKFLOW = """jobs:
  gate:
    runs-on: [self-hosted]
    steps:
      - uses: actions/checkout@v4
      - run: gitleaks detect --redact
      - run: osv-scanner --lockfile=package-lock.json
      - run: checkov -d infra/ --framework terraform
      - run: syft . -o spdx-json > sbom.json
      - run: cosign sign --key awskms:///alias/release $IMAGE
  deploy:
    needs: gate
    environment: production"""
