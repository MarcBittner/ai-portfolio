"""Hand-labelled cases: which rules must fire. Compared with the usual shortcut, "block any delete"."""

from __future__ import annotations

import sys

from .rules import draft_fix, review, verify
from .samples import APP_ONLY, SAMPLES, db, rc, sg_rule, tls


def one(*changes) -> dict:
    return {"resource_changes": list(changes)}


CASES = [
    *[(SAMPLES[k]["title"], SAMPLES[k]["plan"], rules) for k, rules in [
        ("public", {"DB-PUBLIC", "NET-5432"}),
        ("replica", {"DB-PUBLIC", "DB-ENCRYPT", "DB-TLS"}),
        ("newdb", {"DB-ENCRYPT", "DB-BACKUP", "DB-PROTECT"}),
        ("rename", {"DB-DESTROY"}),
        ("safe", set()),
    ]],
    ("Port range that happens to include 5432", one(rc("aws_security_group_rule.debug", ["create"], sg_rule(from_port=1024, to_port=65535, cidr_blocks=["0.0.0.0/0"]))), {"NET-5432"}),
    ("All protocols from anywhere over IPv6", one(rc("aws_vpc_security_group_ingress_rule.any", ["create"], {"ip_protocol": "-1", "cidr_ipv6": "::/0"})), {"NET-5432"}),
    ("HTTPS open on the load balancer", one(rc("aws_security_group_rule.https", ["create"], sg_rule(from_port=443, to_port=443, cidr_blocks=["0.0.0.0/0"]))), set()),
    ("Outbound rule to anywhere", one(rc("aws_security_group_rule.out", ["create"], sg_rule(type="egress", cidr_blocks=["0.0.0.0/0"]))), set()),
    ("Postgres from the app only", one(rc("aws_security_group_rule.app", ["create"], sg_rule(**APP_ONLY))), set()),
    ("TLS enforced", one(rc("aws_db_parameter_group.main", ["update"], tls("1"))), set()),
    ("Old firewall rule removed", one(rc("aws_security_group_rule.old", ["delete"], None, sg_rule(cidr_blocks=["0.0.0.0/0"]))), set()),
    ("Encryption missing on a live database", one(rc("aws_db_instance.legacy", ["update"], db(storage_encrypted=False), db())), {"DB-ENCRYPT"}),
]


def run() -> dict:
    rows, fixes_ok, fixable = [], 0, 0
    for title, plan, expected in CASES:
        got = {f["rule"] for f in review(plan)["findings"]}
        baseline_blocks = any("delete" in c["change"]["actions"] for c in plan["resource_changes"])
        edits = draft_fix(plan)
        if edits:
            fixable += 1
            fixes_ok += verify(plan, edits)["accepted"]
        rows.append({"case": title, "expected": sorted(expected), "got": sorted(got), "ok": got == expected,
                     "baseline_ok": baseline_blocks == bool(expected)})
    return {"rows": rows, "total": len(rows), "gate_correct": sum(r["ok"] for r in rows),
            "baseline_correct": sum(r["baseline_ok"] for r in rows), "fixes_ok": fixes_ok, "fixes_total": fixable}


if __name__ == "__main__":
    r = run()
    for row in r["rows"]:
        print("ok  " if row["ok"] else "FAIL", row["case"], row["got"])
    print(f"{r['gate_correct']}/{r['total']} cases, {r['fixes_ok']}/{r['fixes_total']} drafted fixes pass the re-check")
    sys.exit(0 if r["gate_correct"] == r["total"] and r["fixes_ok"] == r["fixes_total"] else 1)
