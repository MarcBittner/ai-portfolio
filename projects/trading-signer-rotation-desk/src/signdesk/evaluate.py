"""Offline eval of the deterministic gates, per class. Labels come from the fault each case
was built with, not from running the code under test."""
from __future__ import annotations

import random

from signdesk import scan, triage
from signdesk.audit import AuditLog
from signdesk.signer import ALLOWLIST, CHAIN_ID, Refused, Signer

FAULTS = ("ok", "wrong_chain", "replay", "not_allowlisted", "over_limit", "needs_approval")
DIGEST = "sha256:" + "a" * 64


def signing_cases(n: int = 20) -> dict[str, list[int]]:
    rng, out = random.Random(7), {f: [0, 0] for f in FAULTS}
    for fault in FAULTS:
        for _ in range(n):
            signer = Signer(AuditLog())
            req = {"to": rng.choice(list(ALLOWLIST)), "amount_usd": rng.randint(1, 10_000), "chain_id": CHAIN_ID, "nonce": 5}
            if fault == "wrong_chain":
                req["chain_id"] = rng.choice([1, 10, 137])
            elif fault == "replay":
                signer.sign(dict(req))
            elif fault == "not_allowlisted":
                req["to"] = f"0x{rng.randrange(16**6):06X}"
            elif fault == "over_limit":
                req["amount_usd"] = rng.randint(100_001, 900_000)
            elif fault == "needs_approval":
                req["amount_usd"] = rng.randint(10_001, 100_000)
            try:
                signer.sign(req, ["ops-lead", "ops-lead"] if fault == "needs_approval" else [])
                got = "ok"
            except Refused as e:
                got = e.code
            out[fault][0] += got == fault
            out[fault][1] += 1
    return out


def _deploy(image: str = "app@" + DIGEST, extra: str = "") -> str:
    return (f"kind: Deployment\nmetadata: {{name: s}}\nspec:\n  template:\n    spec:\n      securityContext: {{runAsNonRoot: true}}\n"
            f"      containers:\n        - name: c\n          image: {image}\n          resources: {{limits: {{cpu: 1}}}}\n{extra}")


SCAN_CASES = {
    "privileged-container": ("a.yaml", _deploy(extra="          securityContext: {privileged: true}\n")),
    "image-not-pinned": ("a.yaml", _deploy(image="app:latest")),
    "plaintext-secret": ("a.yaml", _deploy(extra="          env: [{name: API_TOKEN, value: abc}]\n")),
    "eks-public-endpoint": ("a.tf", 'resource "aws_eks_cluster" "x" {\n  name = "x"\n}\n'),
    "kms-no-rotation": ("a.tf", 'resource "aws_kms_key" "x" {\n  description = "x"\n}\n'),
    "sign-any-key": ("a.tf", 'data "aws_iam_policy_document" "x" {\n  statement {\n    actions = ["kms:Sign"]\n'
                             '    resources = ["*"]\n  }\n}\n'),
    "action-not-pinned": ("workflow.yml", "- uses: actions/checkout@v4\n"),
    "static-cloud-keys": ("workflow.yml", "aws-secret-access-key: x\n"),
    "clean": ("a.yaml", _deploy()),
}


def scan_results() -> dict[str, list[int]]:
    out = {}
    for label, (path, text) in SCAN_CASES.items():
        rules = {f["rule"] for f in scan.scan_file(path, text)}
        out[label] = [int(not rules if label == "clean" else label in rules), 1]
    return out


def incident_results() -> dict[str, list[int]]:
    from signdesk.samples import INCIDENTS

    return {k: [int(triage.rules_action(triage.detect(v["events"])) == v["expected"]), 1] for k, v in INCIDENTS.items()}


def report() -> dict:
    groups = {"signing policy": signing_cases(), "change scanner": scan_results(), "incident detectors": incident_results()}
    rows = [{"group": g, "class": c, "passed": p, "total": t} for g, cases in groups.items() for c, (p, t) in cases.items()]
    return {"rows": rows, "gate": "pass" if all(r["passed"] == r["total"] for r in rows) else "fail"}


if __name__ == "__main__":
    result = report()
    for r in result["rows"]:
        print(f"{r['group']:20} {r['class']:24} {r['passed']}/{r['total']}")
    print("gate:", result["gate"])
    raise SystemExit(result["gate"] != "pass")
