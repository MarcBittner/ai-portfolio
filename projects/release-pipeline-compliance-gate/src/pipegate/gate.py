from __future__ import annotations

CHANGES = [
    {
        "id": "db-unencrypted", "label": "Terraform change adds a database with storage encryption off", "stage": "iac-scan", "severity": "high",
        "rule": "RDS storage must be encrypted", "controls": ["HIPAA 164.312(a)(2)(iv)", "SOC 2 CC6.1", "ISO 27001 A.8.24"],
        "evidence": 'resource "aws_db_instance" "imaging" { storage_encrypted = false }',
        "fix": "Set storage_encrypted = true and a kms_key_id; the module default already does.",
    },
    {
        "id": "bucket-public", "label": "Terraform change drops the public access block on the scan-exports bucket", "stage": "iac-scan", "severity": "high",
        "rule": "S3 buckets holding PHI must block public access", "controls": ["HIPAA 164.312(e)(1)", "SOC 2 CC6.6", "ISO 27001 A.8.3"],
        "evidence": 'resource "aws_s3_bucket_public_access_block" "exports" { block_public_acls = false }',
        "fix": "Restore all four block_* flags; use the exports module instead of a raw bucket.",
    },
    {
        "id": "dep-cve", "label": "Pull request pins a dependency with a known critical CVE", "stage": "dependency-risk", "severity": "high",
        "rule": "No critical or high CVE in the lockfile", "controls": ["SOC 2 CC7.1", "ISO 27001 A.8.8", "HIPAA 164.308(a)(1)(ii)(A)"],
        "evidence": "requirements.lock: pyyaml==5.3.1 (CVE-2020-14343, CVSS 9.8)",
        "fix": "Bump to pyyaml>=6.0.1 and regenerate the lockfile.",
    },
    {
        "id": "image-unsigned", "label": "Release image was pushed without a signature", "stage": "signing", "severity": "medium",
        "rule": "Only signed images may be deployed", "controls": ["SOC 2 CC8.1", "ISO 27001 A.8.32"],
        "evidence": "ghcr.io/org/imaging-api@sha256:9f2c… has no cosign signature",
        "fix": "Sign in the build job with keyless cosign; the admission policy then accepts it.",
    },
    {
        "id": "secret-leak", "label": "AI-generated patch includes an access key in a test fixture", "stage": "secret-scan", "severity": "high",
        "rule": "No credentials in the repository", "controls": ["HIPAA 164.312(d)", "SOC 2 CC6.1", "ISO 27001 A.5.17"],
        "evidence": "tests/fixtures/s3.py:12 AKIA…EXAMPLE",
        "fix": "Remove it, rotate the key, and read it from the secret store. AI-written code goes through the same gate.",
    },
    {
        "id": "no-owner-tag", "label": "New EKS node group has no owner tag", "stage": "iac-scan", "severity": "low",
        "rule": "Every resource carries an owner tag", "controls": ["SOC 2 CC6.1", "ISO 27001 A.5.9"],
        "evidence": 'resource "aws_eks_node_group" "batch" { tags = {} }',
        "fix": "Add tags.owner; the provider default_tags block can supply it.",
    },
]
IDS = [c["id"] for c in CHANGES]
BY_ID = {c["id"]: c for c in CHANGES}
STAGES = ["secret-scan", "iac-scan", "dependency-risk", "signing"]
FRAMEWORKS = ["HIPAA", "SOC 2", "ISO 27001"]
RANK = {"high": 0, "medium": 1, "low": 2}


class GateError(ValueError):
    pass


def run(active: list[str], waivers: list[str] | None = None) -> dict:
    waivers = waivers or []
    for i in [*active, *waivers]:
        if i not in BY_ID:
            raise GateError(f"unknown change: {i}")
    findings = sorted((BY_ID[i] for i in dict.fromkeys(active)), key=lambda c: (RANK[c["severity"]], c["id"]))
    stages = []
    for s in STAGES:
        hits = [f for f in findings if f["stage"] == s]
        blocking = [f for f in hits if f["severity"] in ("high", "medium") and f["id"] not in waivers]
        stages.append({"stage": s, "status": "fail" if blocking else ("warn" if hits else "pass"), "findings": [f["id"] for f in hits]})
    blocking_ids = [f["id"] for f in findings if f["severity"] in ("high", "medium") and f["id"] not in waivers]
    coverage = {fw: sorted({c for f in findings for c in f["controls"] if c.startswith(fw)}) for fw in FRAMEWORKS}
    return {
        "verdict": "blocked" if blocking_ids else "release",
        "blocking": blocking_ids,
        "stages": stages,
        "findings": [{**f, "waived": f["id"] in waivers} for f in findings],
        "controls_hit": coverage,
        "next": "Deploy proceeds to the canary step." if not blocking_ids else "Merge is blocked. Nothing reaches the cluster until each blocking finding is fixed.",
        "workflow": WORKFLOW,
    }


WORKFLOW = """jobs:
  gate:
    steps:
      - uses: gitleaks/gitleaks-action@v2        # secret-scan
      - run: terraform plan -out tf.plan && terraform show -json tf.plan > plan.json
      - run: checkov -f plan.json --check CKV_AWS_16,CKV_AWS_53 --hard-fail-on HIGH   # iac-scan
      - run: pip-audit -r requirements.lock --strict                                   # dependency-risk
      - run: cosign sign --yes $IMAGE@$DIGEST                                           # signing
  deploy:
    needs: gate
    environment: production                       # canary + automated rollback follow"""
