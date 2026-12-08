"""Regression gate on labelled samples. `python -m attackpath.evaluate [--write FILE]`

The samples were written together with the checks, so this catches regressions; it is not an
accuracy claim about Terraform in general. The triage rows run the code matcher with no model.
"""

from __future__ import annotations

import sys

from . import ai
from .backlog import analyze
from .repo import load_sample
from .reports import REPORTS

EXPECTED_FINDINGS = {
    "admin-port": 1, "imdsv1": 1, "wildcard-iam": 1, "public-bucket": 1, "public-db": 1, "open-db-port": 1,
    "db-unencrypted": 1, "open-url": 1, "no-kms-rotation": 1, "trail": 1, "plain-secret": 1,
}
EXPECTED_TARGETS = [
    "aws_db_instance.analytics", "aws_db_instance.member_records", "aws_s3_bucket.intake_uploads",
    "aws_s3_bucket.session_transcripts", "aws_secretsmanager_secret.records_db",
]


def run() -> dict:
    exposed, hardened = analyze(load_sample("exposed")), analyze(load_sample("hardened"))
    got: dict[str, int] = {}
    for item in exposed["backlog"]:
        got[item["rule"]] = got.get(item["rule"], 0) + 1
    rows = [{"case": f"check {rule}", "expected": EXPECTED_FINDINGS.get(rule, 0), "got": got.get(rule, 0)}
            for rule in sorted(set(EXPECTED_FINDINGS) | set(got))]
    targets = sorted({p["target"] for p in exposed["paths"]})
    rows.append({"case": "sensitive stores reached (exposed repo)", "expected": len(EXPECTED_TARGETS),
                 "got": len(set(targets) & set(EXPECTED_TARGETS)) if set(targets) <= set(EXPECTED_TARGETS) else -1})
    rows.append({"case": "attack paths (hardened repo, negative control)", "expected": 0, "got": len(hardened["paths"])})
    rows.append({"case": "findings (hardened repo, negative control)", "expected": 0, "got": len(hardened["backlog"])})
    offline = lambda *_: ("", "offline", "eval runs without a model")  # noqa: E731
    for key, (_, rule, text) in REPORTS.items():
        result = ai.triage(text, exposed, call=offline)
        matched = result["item"]["rule"] if result["item"] else None
        rows.append({"case": f"report triage: {key}", "expected": rule or "no match", "got": matched or "no match"})
    for row in rows:
        row["pass"] = row["expected"] == row["got"]
    return {"rows": rows, "passed": sum(r["pass"] for r in rows), "total": len(rows)}


def markdown(result: dict) -> str:
    lines = ["# Regression report", "", "Offline, no model. Labelled synthetic samples.", "",
             "| case | expected | got | result |", "|---|---|---|---|"]
    lines += [f"| {r['case']} | {r['expected']} | {r['got']} | {'pass' if r['pass'] else 'FAIL'} |" for r in result["rows"]]
    lines += ["", f"**{result['passed']}/{result['total']} passed.**", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    outcome = run()
    text = markdown(outcome)
    if "--write" in sys.argv:
        with open(sys.argv[sys.argv.index("--write") + 1], "w") as handle:
            handle.write(text)
    print(text)
    sys.exit(0 if outcome["passed"] == outcome["total"] else 1)
