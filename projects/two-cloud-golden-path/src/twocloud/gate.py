"""Change gate: fails a Terraform or Terragrunt diff that makes production less safe.

Reads the added and removed lines of a unified diff. Text with no +/- lines is a whole file: all of it is new.
"""

from __future__ import annotations

import re
import sys

ADDED = [
    ("CG-001", "Opens access to the whole internet", r'"0\.0\.0\.0/0"|"::/0"|"allUsers"|INGRESS_TRAFFIC_ALL|ingress\s*=\s*"public"'),
    ("CG-002", "Makes a database or bucket public", r'publicly_accessible\s*=\s*true|ipv4_enabled\s*=\s*true|block_public_(?:acls|policy)\s*=\s*false'),
    ("CG-003", "Grants an admin-level or wildcard permission", r'roles/(?:owner|editor)\b|AdministratorAccess|Action"?\s*[=:]\s*\[?\s*"(?:[a-z0-9]+:)?\*"'),
    ("CG-004", "Writes a secret value into code", r'(?i)(?:api_key|password|client_secret|secret_value|secret_key|token)\w*"?\s*=\s*"(?!\$\{|arn:)[A-Za-z0-9_\-+/=]{8,}"'),
    ("CG-005", "Turns off encryption", r'(?:storage_encrypted|sqs_managed_sse_enabled|encrypt)\s*=\s*false'),
    ("CG-006", "Runs the container with more privilege", r'privileged\s*=\s*true|readonlyRootFilesystem\s*=\s*false|user\s*=\s*"(?:root|0)"'),
]
REMOVED = [
    ("CG-007", "Removes a monitor", r'resource\s+"datadog_monitor"'),
    ("CG-008", "Removes a dead-letter queue or rollback", r'redrive_policy|dead_letter_policy|deployment_circuit_breaker'),
    ("CG-009", "Removes or shortens audit retention", r'audit_retention_days|retention_in_days|retention_days'),
]

CHANGES = {
    "open-db": {"title": "Debug fix: open the database", "diff": (
        ' resource "aws_db_instance" "db" {\n-  publicly_accessible         = false\n+  publicly_accessible         = true\n }\n'
        ' resource "aws_security_group_rule" "db" {\n+  cidr_blocks = ["0.0.0.0/0"]\n }\n')},
    "quick-key": {"title": "Hard-coded key and admin role", "diff": (
        '+  model_api_key = "demo9f3kq2lmz8xw4"\n+  role          = "roles/editor"\n')},
    "quiet-pager": {"title": "Silence a noisy pager", "diff": (
        '-resource "datadog_monitor" "aws_fast_burn" {\n-  message = "99.9% SLO burning 14.4x"\n-}\n'
        '-  redrive_policy = jsonencode({ maxReceiveCount = 5 })\n')},
    "scale-up": {"title": "Safe change: more replicas", "diff": ('-  min_replicas = 2\n+  min_replicas = 4\n')},
    "longer-retention": {"title": "Safe change: keep audit logs longer", "diff": ('-  audit_retention_days = 2190\n+  audit_retention_days = 2555\n')},
}


def _split(diff: str) -> tuple[list[str], list[str]]:
    lines = diff.splitlines()
    if not any(line.startswith(("+", "-")) for line in lines):
        return [line for line in lines if line.strip()], []
    added, removed = [], []
    for line in lines:
        if line.startswith(("+++", "---", "@@", "diff ", "index ", " ")):
            continue
        if line.startswith("-"):
            removed.append(line[1:])
        elif line.strip():
            added.append(line[1:] if line.startswith("+") else line)
    return added, removed


def _retention_kept(line: str, added: list[str]) -> bool:
    old = re.search(r"(\w*retention\w*)\s*=\s*(\d+)", line)
    if not old:
        return False
    return any((m := re.search(rf"\b{old.group(1)}\s*=\s*(\d+)", a)) and int(m.group(1)) >= int(old.group(2)) for a in added)


def check(diff: str) -> dict:
    added, removed = _split(diff)
    hits = []
    for rid, title, pattern in ADDED:
        for line in added:
            if re.search(pattern, line):
                hits.append({"rule_id": rid, "title": title, "line": "+ " + line.strip()})
                break
    for rid, title, pattern in REMOVED:
        for line in removed:
            m = re.search(pattern, line)
            if not m:
                continue
            if rid == "CG-009" and _retention_kept(line, added):
                continue
            # an edited line is not a removal if the same setting is added back
            if rid != "CG-009" and any(m.group(0) in a for a in added):
                continue
            hits.append({"rule_id": rid, "title": title, "line": "- " + line.strip()})
            break
    return {"passed": not hits, "violations": hits, "lines_checked": len(added) + len(removed)}


if __name__ == "__main__":
    result = check(sys.stdin.read())
    for v in result["violations"]:
        print(f'{v["rule_id"]} {v["title"]}: {v["line"]}')
    print("PASS" if result["passed"] else "FAIL")
    sys.exit(0 if result["passed"] else 1)
