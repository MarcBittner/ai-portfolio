"""Labelled cases, including near misses, plus a check that every fix works."""

from .gate import apply_fixes, scan
from .samples import SAMPLES, USAGE


def _tf(kind: str, body: str) -> dict[str, str]:
    return {"case.tf": f'resource "{kind}" "x" {{\n{body}\n}}\n'}


def _policy(action: str, resource: str) -> str:
    doc = (f'{{"Statement": [{{"Effect": "Allow", "Action": {action}, '
           f'"Resource": {resource}}}]}}')
    return f"  policy = <<JSON\n{doc}\nJSON"


def _sg(port: int, cidr: str) -> str:
    return (f"  ingress {{\n    from_port = {port}\n    to_port = {port}\n"
            f'    cidr_blocks = ["{cidr}"]\n  }}')


CASES: list[tuple[str, dict[str, str], set[str]]] = [
    ("public ACL", _tf("aws_s3_bucket_acl", '  acl = "public-read"'), {"S3-PUBLIC"}),
    ("private ACL", _tf("aws_s3_bucket_acl", '  acl = "private"'), set()),
    ("commented-out block setting",
     _tf("aws_s3_bucket_public_access_block",
         "  block_public_acls = true\n  block_public_policy = true\n"
         "  ignore_public_acls = true\n  # restrict_public_buckets = true"),
     {"S3-PUBLIC"}),
    ("admin policy", _tf("aws_iam_policy", _policy('"*"', '"*"')), {"IAM-WIDE"}),
    ("service wildcard on everything",
     _tf("aws_iam_policy", _policy('["s3:*"]', '"*"')), {"IAM-WIDE"}),
    ("scoped policy",
     _tf("aws_iam_policy", _policy('["s3:GetObject"]', '"arn:aws:s3:::a/*"')), set()),
    ("SSH to the world", _tf("aws_security_group", _sg(22, "0.0.0.0/0")), {"NET-OPEN"}),
    ("HTTPS to the world", _tf("aws_security_group", _sg(443, "0.0.0.0/0")), set()),
    ("SSH from inside", _tf("aws_security_group", _sg(22, "10.0.0.0/8")), set()),
    ("public balancer, no WAF", _tf("aws_lb", "  internal = false"), {"LB-NO-WAF"}),
    ("internal balancer", _tf("aws_lb", "  internal = true"), set()),
    ("bucket open to allUsers",
     _tf("google_storage_bucket_iam_member", '  member = "allUsers"'), {"GCS-PUBLIC"}),
    ("unencrypted database", _tf("aws_db_instance", '  engine = "postgres"'),
     {"DATA-PLAIN"}),
    ("encrypted volume", _tf("aws_ebs_volume", "  encrypted = true"), set()),
    ("privileged pod",
     {"p.yaml": "kind: Pod\nmetadata: {name: x}\nspec:\n  containers:\n"
                "    - name: a\n      securityContext: {privileged: true}\n"},
     {"K8S-PRIV"}),
    ("ordinary pod",
     {"p.yaml": "kind: Pod\nmetadata: {name: x}\nspec:\n  containers:\n    - name: a\n"},
     set()),
]


def run() -> dict:
    rows = []
    for name, files, expected in CASES:
        got = {f.rule for f in scan(files)}
        rows.append({"case": name, "expected": sorted(expected), "got": sorted(got),
                     "ok": got == expected})
    fixes = []
    for key, s in SAMPLES.items():
        left = scan(apply_fixes(s["files"], s["usage"]), s["usage"])
        fixes.append({"sample": key, "left": [f.rule for f in left], "ok": not left})
    # Without an access log the gate must not invent a narrower IAM policy.
    blind = [f.rule for f in scan(apply_fixes(SAMPLES["214"]["files"], {}))]
    refused = blind == ["IAM-WIDE"]
    passed = all(r["ok"] for r in rows + fixes) and refused
    return {"passed": passed, "cases": rows, "fixes": fixes,
            "refuses_without_access_log": refused, "usage_roles": len(USAGE)}


if __name__ == "__main__":
    result = run()
    for r in result["cases"]:
        print("ok " if r["ok"] else "BAD", r["case"], r["got"])
    for r in result["fixes"]:
        print("ok " if r["ok"] else "BAD", "fix sample", r["sample"], r["left"])
    print("refuses without access log:", result["refuses_without_access_log"])
    raise SystemExit(0 if result["passed"] else 1)
